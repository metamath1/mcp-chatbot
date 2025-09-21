from dotenv import load_dotenv

# from anthropic import Anthropic
from google import genai
from google.genai import types
from google.genai.types import ModelContent, UserContent, Part

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

from contextlib import AsyncExitStack
import json
import asyncio

load_dotenv()

class MCP_ChatBot:
    def __init__(self):
        self.exit_stack = AsyncExitStack()
        self.gemini = genai.Client()
        
        # Tools list required for Anthropic API
        self.available_tools = []
        
        # Prompts list for quick display 
        self.available_prompts = []
        
        # Sessions dict maps tool/prompt names or resource URIs to MCP client sessions
        self.sessions = {}
        self.session_list = []

    async def connect_to_server(self, server_name, server_config):
        """Connect to an MCP server running with SSE transport"""
        try:
            if 'url' in server_config.keys():
                # for streamable-http server: 
                print(f"Initialized Streamable-HTTP client... : {server_name}")
                server_url = server_config['url']
                
                read_stream, write_stream, _ = await self.exit_stack.enter_async_context(
                    streamablehttp_client(url=server_url)
                )
                session = await self.exit_stack.enter_async_context(
                    ClientSession(read_stream, write_stream)
                )
                
                # Initialize
                await session.initialize()

            else:
                print(f"Initialized STDIO client... : {server_name}")
                server_params = StdioServerParameters(**server_config)
                stdio_transport = await self.exit_stack.enter_async_context(
                    stdio_client(server_params)
                )
                read, write = stdio_transport
                session = await self.exit_stack.enter_async_context(
                    ClientSession(read, write)
                )
                
                # Initialize
                await session.initialize()
            
            self.session_list.append(session)

            try:
                # List available tools
                # gemini는 session을 직접 전달 받아 도구를 알아서 호출하므로 
                # 도구 목록을 미리 알아둘 필요는 없음
                # 다만 사용자가 어떤 도구들이 있는지 알 수 있도록
                # 도구 목록을 보여주기 위해서 도구 목록을 self.available_tools에 저장
                print(f"Listing tools... : {server_name}")
                response = await session.list_tools()
                for tool in response.tools:
                    # print(f"{server_name}에서 도구 {tool.name} 추가")
                    self.sessions[tool.name] = session
                    
                    self.available_tools.append({
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.inputSchema
                    })
                print("\nConnected to server with tools:", [tool['name'] for tool in self.available_tools])
            
                # List available prompts
                # 현재 gemini에서는 프롬프트를 직접 호출하는 기능이 없으므로
                print(f"Listing prompts... : {server_name}")
                prompts_response = await session.list_prompts()
                if prompts_response and prompts_response.prompts:
                    for prompt in prompts_response.prompts:
                        # print(f"{server_name}에서 프롬프트 {prompt.name} 추가")
                        self.sessions[prompt.name] = session
                        self.available_prompts.append({
                            "name": prompt.name,
                            "description": prompt.description,
                            "arguments": prompt.arguments
                        })

                # List available resources
                print(f"Listing resources... : {server_name}")
                resources_response = await session.list_resources()
                if resources_response and resources_response.resources:
                    for resource in resources_response.resources:
                        # print(f"{server_name}에서 리소스 {resource.uri} 추가")
                        resource_uri = str(resource.uri)
                        self.sessions[resource_uri] = session
            
            except Exception as e:
                print(f"Error(Listing...) {e}")
        except Exception as e:
            print(f"Error connecting to {server_name}: {e}")

    async def connect_to_servers(self):
        try:
            # 서버 설정에 로컬 서버를 쓸거면 
            # 로컬 서버를 실행시키고 
            # http://localhost:8000/mcp 으로 설정하면 됨
            with open("server_config_http_g.json", "r") as file:
                data = json.load(file)
            servers = data.get("mcpServers", {})
            for server_name, server_config in servers.items():
                print(f"\nConnect to server: {server_name}")
                await self.connect_to_server(server_name, server_config)
        except Exception as e:
            print(f"Error loading server config: {e}")
            raise
        finally:
            # After connecting to all servers, configure Gemini tools
            if self.available_tools:
                print("\nConfiguring Gemini tools...")
                # https://ai.google.dev/gemini-api/docs/function-calling?hl=ko&example=meeting#mcp
                self.config = types.GenerateContentConfig(
                    temperature=0,
                    tools=self.session_list,
                    automatic_function_calling=genai.types.AutomaticFunctionCallingConfig(
                       disable=True
                    )
                )

    
    async def process_query(self, query):
        messages = [
            UserContent(parts=[Part(text=query)]),
        ]
        
        while True:
            response =  await self.gemini.aio.models.generate_content(
                model="gemini-2.5-flash",
                contents=messages,
                config=self.config,
            )
            print("\nGemini response received.")

            assistant_content = []
            has_tool_use = False
            
            for i, part in enumerate(response.candidates[0].content.parts):
                # 응답에 복수 파트가 있을 때 처리를 보여주기 위해 번호 출력
                print(f"\n--- Part {i+1} ---")
                assistant_content.append(part)

                if part.text is not None:
                    print(part.text)

                elif part.function_call is not None:
                    has_tool_use = True
                    messages.append(
                        ModelContent(
                            parts=assistant_content # part의 리스트
                        )
                    )
                    
                    # Get session and call tool
                    session = self.sessions.get(part.function_call.name)

                    if not session:
                        print(f"Tool '{part.function_call.name}' not found.")
                        break

                    print(f"Calling tool {part.function_call.name} with args {part.function_call.args}")    
                    
                    result = await session.call_tool(
                        part.function_call.name, arguments=part.function_call.args
                    )
                   
                    messages.append(
                        # UserContent(parts=Part(text=result)),    
                        # gemini에서는 result가 문자열이 아니고 CallToolResult()임 에러!!!
                        UserContent(parts = Part( text = str(result) )),    
                    )
            
            # Exit loop if no tool was used
            # 루프 탈출 조건을 간소했음 툴을 쓰지 않았다면 
            # for루프에서 처리한 응답이 모두 일반 text 응답이므로 
            # 쿼리 처리 루프 탈출
            if not has_tool_use:
                break

    async def get_resource(self, resource_uri):
        session = self.sessions.get(resource_uri)
        
        # Fallback for papers URIs - try any papers resource session
        # Fallback: 원래 방법이 실패했을때 대비책을 의미
        # 윗라인에서 resource_uri로 session을 잘 가져왔으면 통과
        # 만약 session이 없으면
        # self.sessions에 키 중에 papers://로 시작하는 것이 있으면
        # 그 세션으로 초기화 
        if not session and resource_uri.startswith("papers://"):
            for uri, sess in self.sessions.items():
                if uri.startswith("papers://"):
                    session = sess
                    break
            
        if not session:
            print(f"Resource '{resource_uri}' not found.")
            return
        
        try:
            # read_resource()는 mcp sdk에서 제공하는 함수
            result = await session.read_resource(uri=resource_uri)
            if result and result.contents:
                print(f"\nResource: {resource_uri}")
                print("Content:")
                print(result.contents[0].text)
            else:
                print("No content available.")
        except Exception as e:
            print(f"Error(get_resource): {e}")
    
    async def list_prompts(self):
        """List all available prompts."""
        if not self.available_prompts:
            print("No prompts available.")
            return
        
        print("\nAvailable prompts:")
        for prompt in self.available_prompts:
            print(f"- {prompt['name']}: {prompt['description']}")
            if prompt['arguments']:
                print(f"  Arguments:")
                for arg in prompt['arguments']:
                    arg_name = arg.name if hasattr(arg, 'name') else arg.get('name', '')
                    print(f"    - {arg_name}")
    
    async def execute_prompt(self, prompt_name, args):
        """Execute a prompt with the given arguments."""
        session = self.sessions.get(prompt_name)
        if not session:
            print(f"Prompt '{prompt_name}' not found.")
            return
        
        try:
            # get_prompt()는 mcp sdk에서 제공하는 함수
            result = await session.get_prompt(prompt_name, arguments=args)
            if result and result.messages:
                prompt_content = result.messages[0].content
                
                # Extract text from content (handles different formats)
                if isinstance(prompt_content, str):
                    text = prompt_content
                elif hasattr(prompt_content, 'text'):
                    text = prompt_content.text
                else:
                    # Handle list of content items
                    text = " ".join( 
                                        item.text if hasattr(item, 'text') else str(item) 
                                        for item in prompt_content
                                   )
                
                # 서버에서 제공하는 프롬프트 기능을 실행해서 얻은 결과를 텍스트로 변환하고
                # 그 텍스트(완성된 프롬프트일 것임)를 process_query()에 넘겨서 
                # 프롬프트 처리 
                print(f"\nExecuting prompt '{prompt_name}'...")
                await self.process_query(text)
        except Exception as e:
            print(f"Error(exe_prompt): {e}")
    
    async def chat_loop(self):
        print("\nMCP Chatbot Started!")
        print("Type your queries or 'quit' to exit.")
        print("Use @folders to see available topics")
        print("Use @<topic> to search papers in that topic")
        print("Use /prompts to list available prompts")
        print("Use /prompt <name> <arg1=value1> to execute a prompt")
        
        while True:
            try:
                query = input("\nQuery: ").strip()
                if not query:
                    continue
        
                if query.lower() == 'quit':
                    break
                
                # Check for @resource syntax first
                if query.startswith('@'):
                    # Remove @ sign  
                    topic = query[1:]
                    if topic == "folders":
                        resource_uri = "papers://folders"
                    else:
                        resource_uri = f"papers://{topic}"
                    await self.get_resource(resource_uri)
                    continue
                
                # Check for /command syntax
                if query.startswith('/'):
                    parts = query.split()
                    command = parts[0].lower()
                    
                    if command == '/prompts':
                        await self.list_prompts()
                    elif command == '/prompt':
                        if len(parts) < 2:
                            print("Usage: /prompt <name> <arg1=value1> <arg2=value2>")
                            continue
                        
                        prompt_name = parts[1]
                        args = {}
                        
                        # Parse arguments
                        for arg in parts[2:]:
                            if '=' in arg:
                                key, value = arg.split('=', 1)
                                args[key] = value
                        
                        await self.execute_prompt(prompt_name, args)
                    else:
                        print(f"Unknown command: {command}")
                    continue
                
                await self.process_query(query)
                    
            except Exception as e:
                print(f"\nError(chat_loop): {str(e)}")
    
    async def cleanup(self):
        await self.exit_stack.aclose()


async def main():
    chatbot = MCP_ChatBot()
    try:
        await chatbot.connect_to_servers()
        await chatbot.chat_loop()
    finally:
        await chatbot.cleanup()


if __name__ == "__main__":
    asyncio.run(main())