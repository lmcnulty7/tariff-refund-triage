"""Print this machine's public IP as the Azure SQL gateway sees it, or nothing if it can already connect.

The gateway rejects an unknown client with error 40615 and names the client IP in the message, so no third-party
"what is my IP" service is needed.
"""
from __future__ import annotations

import re
import time

from azure_deploy.common import connect


def main() -> str:
    for attempt in range(6):
        try:
            connect().close()
            return ""
        except Exception as e:  # noqa: BLE001  driver raises several error classes
            m = re.search(r"IP address '([0-9.]+)'", str(e))
            if m:
                return m.group(1)
            if attempt == 5:
                raise
            time.sleep(20)  # a new server can take a minute to accept logins
    return ""


if __name__ == "__main__":
    print(main())
