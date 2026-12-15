import argparse
import os

from .server import create


def main():
    parser = argparse.ArgumentParser(description="VisionTree 本机方法发现服务")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-library", action="store_true", help="禁用已审库匹配")
    parser.add_argument("--offline", action="store_true", help="不发网络请求，只尝试本地匹配")
    args = parser.parse_args()
    with create(args.port, not args.no_library, args.offline) as server:
        print(f"VisionTree · http://127.0.0.1:{server.server_port}/ · PID {os.getpid()} · Ctrl+C 停止", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
