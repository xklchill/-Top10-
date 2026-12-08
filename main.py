import sys

import uvicorn

HOST = "127.0.0.1"
PORT = 47231


def main() -> None:
    if sys.version_info < (3, 10):
        raise SystemExit("需要 Python 3.10 或更高版本。当前是 " + sys.version.split()[0])
    uvicorn.run("hotlist.main:app", host=HOST, port=PORT, reload=False)


if __name__ == "__main__":
    main()
