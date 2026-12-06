from collections import defaultdict

from backend.app.db import ROOT, transaction

ENTITY = {
    "accounts": "系统账号", "sessions": "登录会话", "owners": "车主档案", "officers": "交警档案",
    "departments": "交警部门", "vehicles": "车辆登记档案", "vehicle_bindings": "车主车辆绑定",
    "laws": "交通法规", "law_articles": "法规条款", "violation_types": "违章类型",
    "devices": "监控设备", "calibrations": "设备校准", "signal_logs": "信号灯采样",
    "uploads": "附件元数据", "violation_intakes": "违章录入单", "intake_evidence": "录入证据关联",
    "intake_reviews": "初审和复审记录", "violations": "正式违章", "decisions": "处罚决定书",
    "payments": "支付及财政凭证", "appeals": "申诉单", "appeal_actions": "申诉过程记录",
    "appeal_evidence": "申诉证据关联", "refunds": "退款流水", "point_entries": "记分流水",
    "field_actions": "现场处置", "field_citations": "预开现场文书", "courses": "课程",
    "study_records": "学习及考试记录", "announcements": "公告", "notifications": "消息投递",
    "audit_logs": "审计日志", "integration_events": "外部对接事件", "import_items": "抓拍批次导入项",
}


def generate():
    with transaction() as db:
        columns = db.all(
            """SELECT TABLE_NAME AS table_name,COLUMN_NAME AS name,COLUMN_TYPE AS type,
                      IS_NULLABLE AS nullable,COLUMN_DEFAULT AS default_value,COLUMN_KEY AS column_key,EXTRA AS extra
               FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE()
               ORDER BY TABLE_NAME,ORDINAL_POSITION""",
        )
        fks = db.all(
            """SELECT TABLE_NAME AS table_name,COLUMN_NAME AS name,REFERENCED_TABLE_NAME AS ref,
                      REFERENCED_COLUMN_NAME AS ref_column FROM information_schema.KEY_COLUMN_USAGE
               WHERE TABLE_SCHEMA=DATABASE() AND REFERENCED_TABLE_NAME IS NOT NULL""",
        )
        ordered = db.all(
            """SELECT TABLE_NAME AS table_name,INDEX_NAME AS name,COLUMN_NAME AS column_name,NON_UNIQUE AS non_unique
               FROM information_schema.STATISTICS
               WHERE TABLE_SCHEMA=DATABASE() ORDER BY TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX""",
        )
    references = {(row["table_name"], row["name"]): f'{row["ref"]}.{row["ref_column"]}' for row in fks}
    by_table = defaultdict(list)
    index_keys = defaultdict(lambda: defaultdict(list))
    for column in columns:
        by_table[column["table_name"]].append(column)
    for row in ordered:
        index_keys[row["table_name"]][(row["name"], row["non_unique"])].append(row["column_name"])
    out = [
        "# MySQL 数据字典", "",
        "由 MySQL 实际表结构生成。表用途见下文，业务约束和事务顺序见 [数据库设计](database-design.md)。", "",
        f"共 {len(by_table)} 张表，{len(columns)} 个字段。", "",
    ]
    for table, title in ENTITY.items():
        if table not in by_table:
            raise ValueError("missing table " + table)
        out += [f"## {title} · `{table}`", "", "| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |", "|---|---|---|---|---|"]
        for item in by_table[table]:
            name = item["name"]
            constraint = {"PRI": "主键", "UNI": "唯一", "MUL": "索引"}.get(item["column_key"], "")
            ref = references.get((table, name))
            flags = [constraint, f"外键 → `{ref}`" if ref else "", item["extra"]]
            default = "—" if item["default_value"] is None else f'`{item["default_value"]}`'
            out.append(
                f"| `{name}` | `{item['type']}` | {'是' if item['nullable'] == 'YES' else '否'} | {default} | "
                + ("，".join(flag for flag in flags if flag) or "—") + " |",
            )
        out.append("")
        for (index, non_unique), members in index_keys[table].items():
            if not index.startswith("idx_") and len(members) < 2:
                continue
            columns_text = "、".join(f"`{column}`" for column in members)
            out.append(f"- {'普通索引' if non_unique else '唯一约束'} `{index}`（{columns_text}）")
        out.append("")
    (ROOT / "docs" / "data-dictionary.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    generate()
