import argparse
import os

from backend.app.db import ROOT, transaction
from scripts.demo_media import install_media


def install(seed):
    scripts = ["01_schema.sql"]
    if seed:
        scripts.append("02_seed.sql")
    with transaction() as db:
        for script in scripts:
            content = (ROOT / "db" / script).read_text(encoding="utf-8")
            without_comments = "\n".join(line for line in content.splitlines() if not line.lstrip().startswith("--"))
            for statement in without_comments.split(";"):
                if statement.strip():
                    db.execute(statement)
    if seed:
        install_media(link_seed=True)
    print(f"Initialized {os.getenv('DB_NAME', 'traffic_demo')} with {', '.join(scripts)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="在已经创建好的 MySQL 8.4 数据库执行项目 DDL")
    parser.add_argument("--seed", action="store_true", help="载入虚构课程样例")
    options = parser.parse_args()
    install(options.seed)
