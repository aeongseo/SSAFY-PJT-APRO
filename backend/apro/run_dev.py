"""Windows 로컬 개발용 백엔드 런처.

uvicorn.run() 은 Windows 에서 강제로 ProactorEventLoop 를 생성하므로,
aiomqtt 가 필요로 하는 add_reader/add_writer 가 NotImplementedError 로 실패한다.
이 런처는 Server 인스턴스를 만들고 asyncio.run() 으로 직접 구동해
미리 설정한 SelectorEventLoop 정책이 유지되도록 한다.

운영 환경(Linux 컨테이너)에서는 Dockerfile 이 uvicorn 을 직접 실행하므로
이 파일은 호출되지 않는다.
"""
import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uvicorn

if __name__ == "__main__":
    config = uvicorn.Config(
        "main:app",
        host="0.0.0.0",
        port=8000,
        log_level="info",
        # loop="asyncio" 로 두면 uvicorn 의 windows 전용 ProactorEventLoop 재설정 코드를
        # 우회하고, asyncio.run() 이 사용한 SelectorEventLoop 가 그대로 쓰인다.
        loop="asyncio",
    )
    server = uvicorn.Server(config)
    asyncio.run(server.serve())
