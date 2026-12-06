# MySQL 数据字典

由 MySQL 实际表结构生成。表用途见下文，业务约束和事务顺序见 [数据库设计](database-design.md)。

共 34 张表，286 个字段。

## 系统账号 · `accounts`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `username` | `varchar(50)` | 否 | — | 唯一 |
| `password_hash` | `varchar(200)` | 否 | — | — |
| `role` | `enum('owner','officer','admin')` | 否 | — | 索引 |
| `active` | `tinyint(1)` | 否 | `1` | — |
| `permissions` | `json` | 是 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_accounts_role_active`（`role`、`active`、`created_at`）

## 登录会话 · `sessions`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `token_hash` | `char(64)` | 否 | — | 主键 |
| `account_id` | `bigint` | 否 | — | 索引，外键 → `accounts.id` |
| `expires_at` | `datetime` | 否 | — | — |

- 普通索引 `idx_sessions_account`（`account_id`）

## 车主档案 · `owners`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `account_id` | `bigint` | 否 | — | 主键，外键 → `accounts.id` |
| `full_name` | `varchar(80)` | 否 | — | — |
| `identity_no` | `varchar(32)` | 否 | — | 唯一 |
| `phone` | `varchar(30)` | 是 | — | — |
| `email` | `varchar(160)` | 是 | — | — |
| `license_no` | `varchar(40)` | 是 | — | 唯一 |
| `license_class` | `varchar(30)` | 是 | — | — |
| `license_valid_until` | `date` | 是 | — | — |
| `points_opening` | `int` | 否 | `0` | — |
| `cycle_start` | `date` | 是 | — | — |
| `address` | `varchar(250)` | 是 | — | — |
| `notify_sms` | `tinyint(1)` | 否 | `0` | — |
| `notify_app` | `tinyint(1)` | 否 | `1` | — |
| `notify_email` | `tinyint(1)` | 否 | `0` | — |


## 交警档案 · `officers`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `account_id` | `bigint` | 否 | — | 主键，外键 → `accounts.id` |
| `badge_no` | `varchar(40)` | 否 | — | 唯一 |
| `full_name` | `varchar(80)` | 否 | — | — |
| `gender` | `varchar(12)` | 是 | — | — |
| `department_id` | `bigint` | 否 | — | 索引，外键 → `departments.id` |
| `rank_code` | `enum('officer','assistant','squad_lead','brigade_lead')` | 否 | — | — |
| `phone` | `varchar(30)` | 是 | — | — |
| `enforcement_no` | `varchar(40)` | 否 | — | 唯一 |
| `jurisdiction` | `varchar(250)` | 是 | — | — |


## 交警部门 · `departments`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `name` | `varchar(100)` | 否 | — | 唯一 |
| `region` | `varchar(100)` | 否 | — | — |
| `parent_id` | `bigint` | 是 | — | 索引，外键 → `departments.id` |


## 车辆登记档案 · `vehicles`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `plate_no` | `varchar(20)` | 否 | — | 索引 |
| `plate_color` | `varchar(20)` | 否 | — | — |
| `vehicle_type` | `varchar(30)` | 否 | — | — |
| `vin` | `varchar(17)` | 否 | — | 唯一 |
| `engine_no` | `varchar(40)` | 是 | — | — |
| `model` | `varchar(80)` | 是 | — | — |
| `color` | `varchar(25)` | 是 | — | — |
| `registered_on` | `date` | 是 | — | — |
| `usage_type` | `varchar(30)` | 否 | — | — |
| `registered_owner_name` | `varchar(80)` | 否 | — | — |
| `registered_owner_identity` | `varchar(32)` | 否 | — | — |

- 唯一约束 `uq_vehicle_plate`（`plate_no`、`plate_color`）

## 车主车辆绑定 · `vehicle_bindings`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `owner_id` | `bigint` | 否 | — | 主键，外键 → `owners.account_id` |
| `vehicle_id` | `bigint` | 否 | — | 主键，外键 → `vehicles.id` |
| `bound_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_bind_vehicle`（`vehicle_id`）
- 唯一约束 `PRIMARY`（`owner_id`、`vehicle_id`）

## 交通法规 · `laws`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `law_no` | `varchar(80)` | 否 | — | 唯一 |
| `title` | `varchar(200)` | 否 | — | — |
| `issuer` | `varchar(150)` | 否 | — | — |
| `effective_on` | `date` | 否 | — | — |
| `kind` | `varchar(40)` | 否 | — | — |
| `scope_text` | `varchar(250)` | 否 | — | — |


## 法规条款 · `law_articles`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `law_id` | `bigint` | 否 | — | 索引，外键 → `laws.id` |
| `article_no` | `varchar(40)` | 否 | — | — |
| `content` | `text` | 否 | — | — |
| `fine_rule` | `varchar(250)` | 是 | — | — |
| `points_rule` | `varchar(250)` | 是 | — | — |
| `interpretation` | `text` | 是 | — | — |
| `active` | `tinyint(1)` | 否 | `1` | — |

- 唯一约束 `uq_article`（`law_id`、`article_no`）

## 违章类型 · `violation_types`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `code` | `varchar(30)` | 否 | — | 唯一 |
| `name` | `varchar(100)` | 否 | — | — |
| `category` | `enum('motor','non_motor','pedestrian')` | 否 | — | — |
| `fine_min` | `decimal(10,2)` | 否 | — | — |
| `fine_max` | `decimal(10,2)` | 否 | — | — |
| `points` | `smallint` | 否 | — | — |
| `procedure_kind` | `enum('simple','general')` | 否 | — | — |
| `article_id` | `bigint` | 否 | — | 索引，外键 → `law_articles.id` |
| `active` | `tinyint(1)` | 否 | `1` | — |


## 监控设备 · `devices`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `device_no` | `varchar(50)` | 否 | — | 唯一 |
| `kind` | `varchar(40)` | 否 | — | — |
| `road` | `varchar(150)` | 否 | — | — |
| `road_position` | `varchar(100)` | 是 | — | — |
| `longitude` | `decimal(10,7)` | 是 | — | — |
| `latitude` | `decimal(9,7)` | 是 | — | — |
| `region` | `varchar(100)` | 否 | — | 索引 |
| `status` | `enum('normal','fault','maintenance','disabled')` | 否 | — | — |
| `calibrated_on` | `date` | 是 | — | — |
| `next_calibration` | `date` | 是 | — | — |

- 普通索引 `idx_devices_region`（`region`、`status`）

## 设备校准 · `calibrations`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `device_id` | `bigint` | 否 | — | 索引，外键 → `devices.id` |
| `calibrated_on` | `date` | 否 | — | — |
| `next_calibration` | `date` | 是 | — | — |
| `result` | `varchar(200)` | 否 | — | — |

- 普通索引 `idx_calibration_device`（`device_id`、`calibrated_on`）

## 信号灯采样 · `signal_logs`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `road` | `varchar(150)` | 否 | — | 索引 |
| `road_position` | `varchar(100)` | 是 | — | — |
| `recorded_at` | `datetime` | 否 | — | — |
| `state_text` | `varchar(200)` | 否 | — | — |

- 普通索引 `idx_signal_road`（`road`、`recorded_at`）

## 附件元数据 · `uploads`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `uploader_id` | `bigint` | 否 | — | 索引，外键 → `accounts.id` |
| `original_name` | `varchar(180)` | 否 | — | — |
| `storage_key` | `char(32)` | 否 | — | 唯一 |
| `mime` | `varchar(80)` | 否 | — | — |
| `byte_size` | `bigint` | 否 | — | — |
| `digest` | `char(64)` | 否 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |


## 违章录入单 · `violation_intakes`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `officer_id` | `bigint` | 否 | — | 索引，外键 → `officers.account_id` |
| `vehicle_id` | `bigint` | 是 | — | 索引，外键 → `vehicles.id` |
| `type_id` | `bigint` | 否 | — | 索引，外键 → `violation_types.id` |
| `device_id` | `bigint` | 是 | — | 索引，外键 → `devices.id` |
| `source` | `enum('monitor','field')` | 否 | — | — |
| `occurred_at` | `datetime` | 否 | — | — |
| `road` | `varchar(150)` | 否 | — | — |
| `road_position` | `varchar(100)` | 是 | — | — |
| `region` | `varchar(100)` | 否 | — | — |
| `longitude` | `decimal(10,7)` | 是 | — | — |
| `latitude` | `decimal(9,7)` | 是 | — | — |
| `subject_name` | `varchar(80)` | 是 | — | — |
| `subject_identity` | `varchar(32)` | 是 | — | — |
| `description` | `text` | 否 | — | — |
| `fine` | `decimal(10,2)` | 否 | — | — |
| `points` | `smallint` | 否 | — | — |
| `recorder_no` | `varchar(60)` | 是 | — | — |
| `status` | `enum('submitted','returned','approved','precheck_failed')` | 否 | — | 索引 |
| `precheck_note` | `text` | 是 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_intake_officer`（`officer_id`、`created_at`）
- 普通索引 `idx_intake_queue`（`status`、`created_at`）

## 录入证据关联 · `intake_evidence`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `intake_id` | `bigint` | 否 | — | 主键，外键 → `violation_intakes.id` |
| `upload_id` | `bigint` | 否 | — | 主键，外键 → `uploads.id` |

- 唯一约束 `PRIMARY`（`intake_id`、`upload_id`）

## 初审和复审记录 · `intake_reviews`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `intake_id` | `bigint` | 否 | — | 索引，外键 → `violation_intakes.id` |
| `reviewer_id` | `bigint` | 否 | — | 索引，外键 → `accounts.id` |
| `stage` | `enum('supervisor','admin')` | 否 | — | — |
| `outcome` | `enum('approve','return')` | 否 | — | — |
| `notes` | `text` | 否 | — | — |
| `reviewed_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_intake_review`（`intake_id`、`id`）

## 正式违章 · `violations`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `violation_no` | `varchar(45)` | 否 | — | 唯一 |
| `intake_id` | `bigint` | 否 | — | 唯一，外键 → `violation_intakes.id` |
| `vehicle_id` | `bigint` | 是 | — | 索引，外键 → `vehicles.id` |
| `liable_owner_id` | `bigint` | 是 | — | 索引，外键 → `owners.account_id` |
| `type_id` | `bigint` | 否 | — | 索引，外键 → `violation_types.id` |
| `occurred_at` | `datetime` | 否 | — | 索引 |
| `due_on` | `date` | 否 | — | — |
| `type_name` | `varchar(100)` | 否 | — | — |
| `law_snapshot` | `text` | 否 | — | — |
| `procedure_kind` | `enum('simple','general')` | 否 | — | — |
| `original_fine` | `decimal(10,2)` | 否 | — | — |
| `original_points` | `smallint` | 否 | — | — |
| `fine` | `decimal(10,2)` | 否 | — | — |
| `points` | `smallint` | 否 | — | — |
| `status` | `enum('unprocessed','processed','revoked')` | 否 | `unprocessed` | 索引 |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_viol_due`（`status`、`due_on`）
- 普通索引 `idx_viol_owner_time`（`liable_owner_id`、`occurred_at`）
- 普通索引 `idx_viol_time`（`occurred_at`、`type_id`）
- 普通索引 `idx_viol_vehicle_time`（`vehicle_id`、`occurred_at`）

## 处罚决定书 · `decisions`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `decision_no` | `varchar(45)` | 否 | — | 唯一 |
| `violation_id` | `bigint` | 否 | — | 唯一，外键 → `violations.id` |
| `operator_id` | `bigint` | 否 | — | 索引，外键 → `accounts.id` |
| `channel` | `enum('online','field','window')` | 否 | — | — |
| `signature` | `varchar(150)` | 否 | — | — |
| `fine_snapshot` | `decimal(10,2)` | 否 | — | — |
| `points_snapshot` | `smallint` | 否 | — | — |
| `decided_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |


## 支付及财政凭证 · `payments`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `order_no` | `varchar(45)` | 否 | — | 唯一 |
| `decision_id` | `bigint` | 否 | — | 索引，外键 → `decisions.id` |
| `payer_id` | `bigint` | 否 | — | 索引，外键 → `accounts.id` |
| `method` | `enum('bank_card','alipay','wechat','unionpay')` | 否 | — | — |
| `fine` | `decimal(10,2)` | 否 | — | — |
| `late_fee` | `decimal(10,2)` | 否 | — | — |
| `amount` | `decimal(10,2)` | 否 | — | — |
| `status` | `enum('pending','paid','failed')` | 否 | `pending` | 索引 |
| `provider_ref` | `varchar(100)` | 是 | — | 唯一 |
| `receipt_no` | `varchar(100)` | 是 | — | 唯一 |
| `paid_at` | `datetime` | 是 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_payment_decision`（`decision_id`、`status`）
- 普通索引 `idx_payment_finance`（`status`、`paid_at`）

## 申诉单 · `appeals`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `appeal_no` | `varchar(45)` | 否 | — | 唯一 |
| `violation_id` | `bigint` | 否 | — | 索引，外键 → `violations.id` |
| `owner_id` | `bigint` | 否 | — | 索引，外键 → `owners.account_id` |
| `kind` | `varchar(50)` | 否 | — | — |
| `reason` | `text` | 否 | — | — |
| `status` | `enum('pending','reviewing','supplement','accepted','rejected','partial')` | 否 | — | 索引 |
| `assigned_to` | `bigint` | 是 | — | 索引，外键 → `officers.account_id` |
| `adjusted_fine` | `decimal(10,2)` | 是 | — | — |
| `adjusted_points` | `smallint` | 是 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_appeal_queue`（`status`、`created_at`）
- 普通索引 `idx_appeal_violation`（`violation_id`、`id`）

## 申诉过程记录 · `appeal_actions`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `appeal_id` | `bigint` | 否 | — | 索引，外键 → `appeals.id` |
| `actor_id` | `bigint` | 否 | — | 索引，外键 → `accounts.id` |
| `action_code` | `varchar(25)` | 否 | — | — |
| `notes` | `text` | 否 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_appeal_actions`（`appeal_id`、`id`）
- 普通索引 `idx_appeal_reviewer`（`actor_id`、`created_at`）

## 申诉证据关联 · `appeal_evidence`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `appeal_id` | `bigint` | 否 | — | 主键，外键 → `appeals.id` |
| `upload_id` | `bigint` | 否 | — | 主键，外键 → `uploads.id` |

- 唯一约束 `PRIMARY`（`appeal_id`、`upload_id`）

## 退款流水 · `refunds`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `refund_no` | `varchar(45)` | 否 | — | 唯一 |
| `payment_id` | `bigint` | 否 | — | 索引，外键 → `payments.id` |
| `appeal_id` | `bigint` | 否 | — | 索引，外键 → `appeals.id` |
| `amount` | `decimal(10,2)` | 否 | — | — |
| `status` | `enum('pending','refunded','failed')` | 否 | `pending` | — |
| `provider_ref` | `varchar(100)` | 是 | — | — |
| `completed_at` | `datetime` | 是 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 唯一约束 `uq_appeal_refund`（`payment_id`、`appeal_id`）

## 记分流水 · `point_entries`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `owner_id` | `bigint` | 否 | — | 索引，外键 → `owners.account_id` |
| `violation_id` | `bigint` | 否 | — | 索引，外键 → `violations.id` |
| `delta` | `smallint` | 否 | — | — |
| `reason` | `varchar(60)` | 否 | — | — |
| `event_key` | `varchar(80)` | 否 | — | 唯一 |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_points_cycle`（`owner_id`、`created_at`）

## 现场处置 · `field_actions`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `intake_id` | `bigint` | 否 | — | 索引，外键 → `violation_intakes.id` |
| `officer_id` | `bigint` | 否 | — | 索引，外键 → `officers.account_id` |
| `kind` | `enum('detain_license','detain_registration','tow')` | 否 | — | — |
| `reason` | `varchar(250)` | 是 | — | — |
| `happened_at` | `datetime` | 否 | — | — |
| `expected_return_at` | `datetime` | 是 | — | — |
| `moved_to` | `varchar(150)` | 是 | — | — |
| `parking_lot` | `varchar(150)` | 是 | — | — |
| `notice_channel` | `varchar(30)` | 是 | — | — |
| `recorder_no` | `varchar(60)` | 否 | — | — |

- 普通索引 `idx_field_intake`（`intake_id`）

## 预开现场文书 · `field_citations`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `intake_id` | `bigint` | 否 | — | 主键，外键 → `violation_intakes.id` |
| `citation_no` | `varchar(45)` | 否 | — | 唯一 |
| `signature` | `varchar(150)` | 否 | — | — |
| `issued_by` | `bigint` | 否 | — | 索引，外键 → `officers.account_id` |
| `issued_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |


## 课程 · `courses`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `course_code` | `varchar(40)` | 否 | — | 唯一 |
| `title` | `varchar(150)` | 否 | — | — |
| `kind` | `enum('full_points','review','voluntary')` | 否 | — | — |


## 学习及考试记录 · `study_records`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `owner_id` | `bigint` | 否 | — | 索引，外键 → `owners.account_id` |
| `course_id` | `bigint` | 否 | — | 索引，外键 → `courses.id` |
| `studied_on` | `date` | 否 | — | — |
| `minutes` | `int` | 否 | — | — |
| `exam_score` | `smallint` | 是 | — | — |
| `completed` | `tinyint(1)` | 否 | `0` | — |
| `external_key` | `varchar(80)` | 否 | — | 唯一 |

- 普通索引 `idx_study_owner_date`（`owner_id`、`studied_on`）

## 公告 · `announcements`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `announcement_no` | `varchar(45)` | 否 | — | 唯一 |
| `title` | `varchar(200)` | 否 | — | — |
| `kind` | `varchar(50)` | 否 | — | — |
| `region` | `varchar(100)` | 是 | — | — |
| `vehicle_type` | `varchar(30)` | 是 | — | — |
| `body` | `text` | 否 | — | — |
| `publish_at` | `datetime` | 否 | — | 索引 |
| `visible_from` | `datetime` | 否 | — | — |
| `expires_at` | `datetime` | 否 | — | — |
| `pinned` | `tinyint(1)` | 否 | `0` | — |
| `author_id` | `bigint` | 否 | — | 索引，外键 → `accounts.id` |

- 普通索引 `idx_announcement_window`（`publish_at`、`visible_from`、`expires_at`）

## 消息投递 · `notifications`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `recipient_id` | `bigint` | 否 | — | 索引，外键 → `accounts.id` |
| `title` | `varchar(180)` | 否 | — | — |
| `body` | `text` | 否 | — | — |
| `source_key` | `varchar(140)` | 否 | — | — |
| `channel` | `enum('inbox','sms','email','app')` | 否 | `inbox` | — |
| `status` | `enum('queued','sent','failed')` | 否 | `queued` | — |
| `read_at` | `datetime` | 是 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 唯一约束 `uq_notification`（`recipient_id`、`source_key`、`channel`）

## 审计日志 · `audit_logs`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `account_id` | `bigint` | 是 | — | 索引，外键 → `accounts.id` |
| `action_code` | `varchar(80)` | 否 | — | 索引 |
| `target` | `varchar(160)` | 是 | — | — |
| `result` | `varchar(25)` | 否 | — | — |
| `details` | `json` | 是 | — | — |
| `occurred_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_audit_action_time`（`action_code`、`occurred_at`）

## 外部对接事件 · `integration_events`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `event_key` | `varchar(140)` | 否 | — | 唯一 |
| `provider` | `varchar(35)` | 否 | — | — |
| `operation` | `varchar(50)` | 否 | — | — |
| `payload` | `json` | 否 | — | — |
| `response_body` | `json` | 是 | — | — |
| `status` | `enum('pending','done','failed')` | 否 | `pending` | 索引 |
| `attempts` | `int` | 否 | `0` | — |
| `last_error` | `varchar(250)` | 是 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |
| `updated_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |

- 普通索引 `idx_integration_pending`（`status`、`id`）

## 抓拍批次导入项 · `import_items`

| 字段 | 类型 | 可空 | 默认值 | 约束或其他属性 |
|---|---|---|---|---|
| `id` | `bigint` | 否 | — | 主键，auto_increment |
| `batch_no` | `varchar(45)` | 否 | — | — |
| `submitted_by` | `bigint` | 否 | — | 索引，外键 → `accounts.id` |
| `officer_id` | `bigint` | 否 | — | 索引，外键 → `officers.account_id` |
| `intake_id` | `bigint` | 是 | — | 索引，外键 → `violation_intakes.id` |
| `payload` | `json` | 否 | — | — |
| `status` | `enum('queued','exception','accepted')` | 否 | — | 索引 |
| `note` | `text` | 是 | — | — |
| `created_at` | `datetime` | 否 | `CURRENT_TIMESTAMP` | DEFAULT_GENERATED |

- 普通索引 `idx_import_queue`（`status`、`id`）
