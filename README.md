# MCP Chatbot Host (Streamable-HTTP)

이 프로젝트는 [deeplearning.ai](https://www.deeplearning.ai)의  
**MCP: Build Rich-Context AI Apps with Anthropic** 강의 예제를 기반으로 만들어진
Streamable-HTTP 프로토콜을 사용하는 MCP 서버들과 연결되는 **MCP 호스트 클라이언트**입니다.

두 가지 버전의 호스트 파일이 있으며, 각각 다른 LLM API를 사용합니다.

Streamable-HTTP 프로토콜을 사용하는 MCP 서버 예제는 [mcp-server-http](https://github.com/metamath1/mcp-server-http)를 참고하세요.

---

## 주요 파일

| 파일명                  | 설명 |
|-------------------------|------|
| `mcp_chatbot_http.py`   | Claude API를 사용하는 MCP 호스트 클라이언트 |
| `mcp_chatbot_http_g.py` | Google Gemini API를 사용하는 MCP 호스트 클라이언트 |
| `server_config_http.json` | Claude 버전용 서버 연결 설정 파일 |
| `server_config_http_g.json` | Gemini 버전용 서버 연결 설정 파일 |

---

## 기능 요약

- **MCP 서버 연결**
  - Streamable-HTTP 및 STDIO 프로토콜을 통한 서버 연결
  - 서버에서 제공하는 도구(tools), 리소스(resources), 프롬프트(prompts) 자동 등록

- **리소스 조회**
  - `@folders` : 사용 가능한 주제 목록 조회
  - `@<topic>` : 특정 주제에 대한 논문 목록 조회

- **프롬프트 관리**
  - `/prompts` : 사용 가능한 프롬프트 목록 출력
  - `/prompt <프롬프트명> <arg1=value1>` : 프롬프트 실행

- **대화형 쿼리**
  - 자연어로 질문 시, 연결된 MCP 서버의 도구를 자동으로 호출하여 응답 생성

---

## 프로젝트 구조

```
mcp-chatbot-host/
│
├── mcp_chatbot_http.py       # Claude API 사용
├── mcp_chatbot_http_g.py     # Gemini API 사용
├── server_config_http.json   # Claude 서버 연결 설정
├── server_config_http_g.json # Gemini 서버 연결 설정
└── README.md                 
```

---

## 설치 및 실행 방법

### 1. 저장소 클론
```bash
git clone https://github.com/<username>/mcp-chatbot-host.git
cd mcp-chatbot-host
```

### 2. 가상환경 생성 및 활성화 (선택 사항)
```bash
python -m venv venv
source venv/bin/activate  # Mac/Linux
venv\Scripts\activate     # Windows
```

### 3. 필요한 패키지 설치
```bash
pip install -r requirements.txt
```

`requirements.txt` 예시:
```
anthropic
python-dotenv
mcp
```

---

## 환경 변수 설정

`.env` 파일에 Claude 또는 Gemini API Key를 설정합니다.

예시 (`.env`):
```
ANTHROPIC_API_KEY=your_claude_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
```

---

## 서버 설정 파일 예시

두 파일 모두 내용 동일

### Claude 버전 (`server_config_http.json`)
```json
{
    "mcpServers": {
        "filesystem": {
            "command": "npx",
            "args": [
                "-y",
                "@modelcontextprotocol/server-filesystem",
                "."
            ]
        },
        "fetch": {
            "command": "uvx",
            "args": ["mcp-server-fetch"]
        },
        "research-server-http": {
            "type": "streamable-http",
            "url": "http://localhost:8000/mcp" 
        }
    }
}
```

### Gemini 버전 (`server_config_http_g.json`)
```json
{
    "mcpServers": {
        "filesystem": {
            "command": "npx",
            "args": [
                "-y",
                "@modelcontextprotocol/server-filesystem",
                "."
            ]
        },
        "fetch": {
            "command": "uvx",
            "args": ["mcp-server-fetch"]
        },
        "research-server-http": {
            "type": "streamable-http",
            "url": "http://localhost:8000/mcp" 
        }
    }
}
```

---

## 실행

### Claude API 버전 실행
```bash
python mcp_chatbot_http.py 또는 uv run mcp_chatbot_http.py
```

### Gemini API 버전 실행
```bash
python mcp_chatbot_http_g.py 또는 uv run mcp_chatbot_http.py
```

---

## 사용 예시

### 기본 대화
```
Query: deep learning 최신 논문 찾아줘
```
Claude 또는 Gemini가 MCP 서버의 도구를 호출하여 결과 반환

### 리소스 조회
```
Query: @folders
Query: @deep_learning
```

### 프롬프트 목록 보기
```
Query: /prompts
```

### 특정 프롬프트 실행
```
Query: /prompt generate_search_prompt topic=deep learning num_papers=5
```

---

## 라이선스
이 프로젝트는 MIT 라이선스를 따릅니다.  
