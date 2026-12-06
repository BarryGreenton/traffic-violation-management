-- 核心读操作示例。先执行 01_schema.sql 和 02_seed.sql，再将 ID 换成实测值。
SET @owner = 1, @vehicle = 1, @case = 1, @from_date = CURRENT_DATE - INTERVAL 90 DAY;

-- 车主只能查询已绑定车辆，行人或非机动车记录按当事人账号查询。
SELECT v.violation_no, c.plate_no, v.occurred_at, i.road, v.fine, v.points, v.status
FROM violations AS v
JOIN violation_intakes AS i ON i.id = v.intake_id
LEFT JOIN vehicles AS c ON c.id = v.vehicle_id
WHERE v.occurred_at >= @from_date
  AND ((v.vehicle_id IS NULL AND v.liable_owner_id = @owner) OR EXISTS (
      SELECT 1 FROM vehicle_bindings AS b
      WHERE b.owner_id = @owner AND b.vehicle_id = v.vehicle_id))
ORDER BY v.occurred_at DESC, v.id DESC
LIMIT 30;

-- 车辆与时间的复合索引验证。
EXPLAIN SELECT id, violation_no, occurred_at, status
FROM violations
WHERE vehicle_id = @vehicle AND occurred_at >= @from_date
ORDER BY occurred_at DESC, id DESC LIMIT 30;

-- 只对当前初审通过的已提交录入单进行管理员复审。
SELECT i.id, i.road, i.officer_id, r.notes, r.reviewed_at
FROM violation_intakes AS i
JOIN intake_reviews AS r ON r.id = (
    SELECT MAX(h.id) FROM intake_reviews AS h WHERE h.intake_id = i.id)
LEFT JOIN devices AS d ON d.id = i.device_id
WHERE i.status = 'submitted' AND r.stage = 'supervisor' AND r.outcome = 'approve'
  AND (i.device_id IS NULL OR d.status = 'normal')
ORDER BY i.created_at;

-- 查询处罚、支付及退款合计。退款在各自的状态和时间口径下单独确认。
SELECT v.violation_no, d.decision_no, p.order_no, p.amount, p.receipt_no,
       (SELECT COALESCE(SUM(r.amount),0) FROM refunds AS r
        WHERE r.payment_id = p.id AND r.status = 'refunded') AS refunded
FROM violations AS v
JOIN decisions AS d ON d.violation_id = v.id
LEFT JOIN payments AS p ON p.decision_id = d.id AND p.status = 'paid'
WHERE v.id = @case;

-- 申诉进度和证据文件元数据。
SELECT a.appeal_no, a.status, h.action_code, h.notes, h.created_at
FROM appeals AS a JOIN appeal_actions AS h ON h.appeal_id = a.id
WHERE a.violation_id = @case
ORDER BY a.id, h.id;

-- 当前周期记分来自期初余额和记分流水。
SELECT o.full_name, o.points_opening + COALESCE(SUM(p.delta),0) AS points_in_cycle
FROM owners AS o LEFT JOIN point_entries AS p ON p.owner_id = o.account_id
AND (o.cycle_start IS NULL OR p.created_at >= o.cycle_start)
WHERE o.account_id = @owner GROUP BY o.account_id, o.full_name, o.points_opening;

-- 按日统计有效违章和地理分布。
SELECT DATE(occurred_at) AS day, COUNT(*) AS cases
FROM violations WHERE status <> 'revoked' AND occurred_at >= @from_date
GROUP BY day ORDER BY day;

SELECT i.region, i.road, AVG(i.longitude) AS longitude, AVG(i.latitude) AS latitude, COUNT(*) AS cases
FROM violations AS v JOIN violation_intakes AS i ON i.id = v.intake_id
WHERE v.status <> 'revoked' AND v.occurred_at >= @from_date
GROUP BY i.region, i.road ORDER BY cases DESC;
