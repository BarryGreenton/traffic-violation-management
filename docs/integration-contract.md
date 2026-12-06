# 外部系统对接

演示默认 `INTEGRATION_MODE=mock`。可在课堂演示车管所校验、支付确认、财政票据、退款、法院案件状态和通知。所有编号都是样例。样例法规、规则和处理期限属于题设和教学假设。

## 配置 HTTPS 网关

在 `.env` 把 `INTEGRATION_MODE` 改为 `http`，填 `INTEGRATION_BASE_URL` 和 `INTEGRATION_TOKEN`。后端发出 `POST /{provider}/{operation}`、JSON 请求和 `Authorization: Bearer …`。可重试业务额外携带稳定的 `Idempotency-Key`。网关要把它映射为供应方的幂等键并支持查询确认。个别请求在课堂版中同步校验，支付、财政、退款、法院以及消息在事件提交后近实时处理。管理员可在「外部对接事件」看到状态、重试次数和法院回执。

| 路径 | 请求的主要数据 | 成功响应示例 |
|---|---|---|
| `dmv/lookup_vehicle` | `plate_no`、`plate_color` | `{"vehicle":null}` 或完整车辆档案，车主姓名、证件、VIN 和使用性质均由网关返回 |
| `dmv/check_vehicle` | 车牌颜色、VIN、姓名、证件 | `{"verified":true}` |
| `dmv/learning` | 证件号、驾驶证号 | `{"records":[{"course_code":"DEMO-VOL","studied_on":"2025-05-01","minutes":40,"exam_score":90,"completed":true,"external_key":"EXT-001"}]}` |
| `bank/charge` | 订单号、金额字符串、渠道 | `{"paid":true,"reference":"BANK-01"}`，终局拒绝返回 `{"paid":false,"final":true}` |
| `treasury/receipt` | 订单号、实缴金额、银行流水号 | `{"receipt_no":"FISCAL-01"}` |
| `bank/refund` | 退款号、原银行流水、金额字符串 | `{"refunded":true,"reference":"REFUND-01"}` |
| `court/refer_case` | 违章号、决定书编号、移送理由 | `{"reference":"CASE-01","status":"received"}` |
| `court/case_status` | 违章号、决定书编号 | `{"reference":"CASE-01","status":"received"}` |
| `monitor/recognize_plate` | 本系统的附件 ID、模拟提示（仅用于测试） | `{"plate_no":"粤A8DE01","plate_color":"蓝"}` |
| `messaging/deliver` | 收件人、渠道、标题和内容 | `{"accepted":true}` |

## 联调前需要准备什么

1. **开通数据源和测试环境。** 车管所、财政、银行、法院分别提供授权环境、字段规范、鉴权凭据、测试账号和可用的异常用例。项目目前只有上述自定义网关合同。官方端点、跨网访问、证件核验结果和真实票据均要联调。
2. **落实支付链路。** 课堂界面提交后由模拟银行返回结果。真实渠道要让车主完成扫码或授权，需要增加渠道 SDK 或支付跳转、验签回调、主动查单及财政对账。HTTP 网关返回未确认时订单仍待确认，网关需用相同幂等键返回最终结果。验收覆盖超时、重复回调和部分退款。
3. **落实抓拍和媒体。** 模拟 OCR 由导入行的提示驱动。接真实 OCR 时为授权网关提供证据读取方式，例如内网限时下载或对象存储签名链接。人工核对车辆全貌、车牌、违法行为和清晰度。设备和路口信号记录现在可在后台填入，待接监控数据源。
4. **接入消息和法律文书。** 站内消息可直接演示。短信、邮件和推送需云服务账号、设备注册、消息模板及送达回执。姓名确认的演示文书需接可信电子签名或签章平台才能作为正式文书。
5. **确认网络联调。** 真实系统使用专线或批准的 HTTPS 网关，保护凭据并限制可读数据。所有凭据放在运行环境，不写进 Git。各接口成功、失败及重复请求应在授权测试环境集中验证。
