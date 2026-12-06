-- 仅供本地课程演示。账号和车辆资料均为虚构。
INSERT IGNORE INTO departments (id,name,region,parent_id) VALUES (1,'演示交警大队','教学区',NULL);
INSERT IGNORE INTO departments (id,name,region,parent_id) VALUES (2,'演示一中队','教学区',1);
INSERT IGNORE INTO departments (id,name,region,parent_id) VALUES (3,'演示外区中队','外区',NULL);

SET @demo_hash = '3e76766e724a86aa163a8dc9de587585:7485c082f532f272c961d92fa6b17cc475086d2c53e84464ff1e55527b1948110909129966108c9e3a17291df3a8b2bf0b04ac471235c86601a14ebb9994f91b';
INSERT IGNORE INTO accounts (id,username,role,password_hash) VALUES
    (1,'owner','owner',@demo_hash),
    (2,'officer','officer',@demo_hash),
    (3,'supervisor','officer',@demo_hash),
    (4,'admin','admin',@demo_hash),
    (5,'owner2','owner',@demo_hash),
    (6,'outside','officer',@demo_hash);
INSERT IGNORE INTO owners (account_id,full_name,identity_no,phone,email,license_no,license_class,license_valid_until,points_opening,cycle_start,address)
VALUES (1,'示例车主','DEMO-OWNER-001','00000000000','owner@example.test','DRIVER-DEMO-01','C1','2099-12-31',10,DATE_SUB(CURRENT_DATE,INTERVAL 30 DAY),'教学区'),
       (5,'另一车主','DEMO-OWNER-002','00000000001','owner2@example.test','DRIVER-DEMO-02','C1','2099-12-31',0,DATE_SUB(CURRENT_DATE,INTERVAL 30 DAY),'外区');
INSERT IGNORE INTO officers (account_id,badge_no,full_name,gender,department_id,rank_code,phone,enforcement_no,jurisdiction)
VALUES (2,'DEMO-P02','示例交警','男',2,'officer','00000000002','DEMO-E02','示范大道、校园北路'),
       (3,'DEMO-P03','示例中队长','女',2,'squad_lead','00000000003','DEMO-E03','教学区'),
       (6,'DEMO-P06','外区交警','男',3,'officer','00000000006','DEMO-E06','外区');

INSERT IGNORE INTO vehicles (id,plate_no,plate_color,vehicle_type,vin,engine_no,model,color,registered_on,usage_type,registered_owner_name,registered_owner_identity)
VALUES (1,'粤A8DE01','蓝','小型汽车','DEMAABC1200000001','ENG-001','演示车型','白','2024-01-01','非营运','示例车主','DEMO-OWNER-001'),
       (2,'粤A8DE02','蓝','小型汽车','DEMAABC1200000002','ENG-002','演示车型','灰','2024-01-01','非营运','示例车主','DEMO-OWNER-001'),
       (3,'粤A8DE03','蓝','小型汽车','DEMAABC1200000003','ENG-003','演示车型','银','2024-01-01','非营运','示例车主','DEMO-OWNER-001'),
       (4,'粤A8DE04','蓝','小型汽车','DEMAABC1200000004','ENG-004','演示车型','黑','2024-01-01','非营运','示例车主','DEMO-OWNER-001'),
       (5,'粤A8DE05','蓝','小型汽车','DEMAABC1200000005','ENG-005','演示车型','蓝','2024-01-01','非营运','示例车主','DEMO-OWNER-001'),
       (6,'粤A8DE06','蓝','小型汽车','DEMAABC1200000006','ENG-006','演示车型','白','2024-01-01','非营运','示例车主','DEMO-OWNER-001'),
       (7,'粤A8DE07','黄','大型汽车','DEMAABC1200000007','ENG-007','演示车型','白','2024-01-01','营运','示例车主','DEMO-OWNER-001'),
       (8,'粤A8DE08','蓝','小型汽车','DEMAABC1200000008','ENG-008','演示车型','白','2024-01-01','非营运','另一车主','DEMO-OWNER-002');
INSERT IGNORE INTO vehicle_bindings (owner_id,vehicle_id) VALUES (1,1),(5,8);

INSERT IGNORE INTO laws (id,law_no,title,issuer,effective_on,kind,scope_text) VALUES
    (1,'DEMO-LAW-01','教学演示道路交通安全条款','课程虚构发布机关','2023-01-01','道路交通安全法','教学区模拟交通场景'),
    (2,'DEMO-LAW-02','教学区道路秩序示例','课程虚构发布机关','2023-01-01','地方性法规','教学区');
INSERT IGNORE INTO law_articles (id,law_id,article_no,content,fine_rule,points_rule,interpretation) VALUES
    (1,1,'模拟第一条','道路出行应遵守演示信号灯和通行标线。','由教学类型库定义','由教学类型库定义','本条只用于本地演示。'),
    (2,2,'模拟第二条','在教学区应按演示规则停车、避让并保持交通秩序。','由教学类型库定义','由教学类型库定义','不得作为实际执法依据。');
INSERT IGNORE INTO violation_types (id,code,name,category,fine_min,fine_max,points,procedure_kind,article_id) VALUES
    (1,'DEMO-PARK','违章停车','motor',50.00,200.00,2,'simple',2),
    (2,'DEMO-LIGHT','闯红灯','motor',200.00,200.00,6,'general',1),
    (3,'DEMO-WALK','行人未遵守信号','pedestrian',20.00,50.00,0,'simple',1),
    (4,'DEMO-BIKE','非机动车逆行','non_motor',20.00,50.00,0,'simple',2),
    (5,'DEMO-SPEED','超速','motor',100.00,200.00,3,'simple',1),
    (6,'DEMO-LANE','不按导向车道行驶','motor',100.00,200.00,1,'simple',1),
    (7,'DEMO-WRONG','逆行','motor',200.00,200.00,3,'simple',1),
    (8,'DEMO-YIELD','未礼让行人','motor',100.00,200.00,3,'simple',1);

INSERT IGNORE INTO devices (id,device_no,kind,road,road_position,longitude,latitude,region,status,calibrated_on,next_calibration) VALUES
    (1,'DEMO-CAM-01','电子警察','示范大道','教学路口',113.3250,23.1500,'教学区','normal',DATE_SUB(CURRENT_DATE,INTERVAL 15 DAY),DATE_ADD(CURRENT_DATE,INTERVAL 15 DAY)),
    (2,'DEMO-CAM-02','测速仪','校园北路','教学北门',113.3230,23.1510,'教学区','maintenance',NULL,NULL);
INSERT IGNORE INTO calibrations (id,device_id,calibrated_on,next_calibration,result) VALUES
    (1,1,DATE_SUB(CURRENT_DATE,INTERVAL 15 DAY),DATE_ADD(CURRENT_DATE,INTERVAL 15 DAY),'演示校准合格');
INSERT IGNORE INTO signal_logs (id,road,road_position,recorded_at,state_text) VALUES
    (1,'示范大道','教学路口',NOW()-INTERVAL 10 MINUTE,'演示采样：东西方向红灯正常');

INSERT IGNORE INTO announcements (id,announcement_no,title,kind,region,body,publish_at,visible_from,expires_at,pinned,author_id) VALUES
    (1,'DEMO-N01','示范大道新增监控设备公示','新增监控设备公示','教学区','教学虚构公告：开放道路演示使用 DEMO-CAM-01。',NOW()-INTERVAL 1 DAY,NOW()-INTERVAL 1 DAY,NOW()+INTERVAL 30 DAY,1,4),
    (2,'DEMO-N02','校园北路通行提醒','交通管制通知',NULL,'教学虚构公告：校园北路答辩期间通行演示。',NOW()-INTERVAL 1 DAY,NOW()-INTERVAL 1 DAY,NOW()+INTERVAL 30 DAY,0,4);
INSERT IGNORE INTO courses (id,course_code,title,kind) VALUES
    (1,'DEMO-REVIEW','年度审验学习（教学样例）','review'),
    (2,'DEMO-FULL','满分学习与科目一（教学样例）','full_points'),
    (3,'DEMO-VOL','交通知识自愿学习（教学样例）','voluntary');
INSERT IGNORE INTO study_records (owner_id,course_id,studied_on,minutes,exam_score,completed,external_key) VALUES
    (1,1,DATE_SUB(CURRENT_DATE,INTERVAL 7 DAY),90,95,1,'DEMO-STUDY-1'),
    (1,3,DATE_SUB(CURRENT_DATE,INTERVAL 3 DAY),45,NULL,1,'DEMO-STUDY-2'),
    (5,3,DATE_SUB(CURRENT_DATE,INTERVAL 2 DAY),40,80,0,'DEMO-STUDY-3');

INSERT IGNORE INTO violation_intakes (id,officer_id,vehicle_id,type_id,device_id,source,occurred_at,road,road_position,region,longitude,latitude,description,fine,points,status) VALUES
    (1,2,1,1,1,'monitor',NOW()-INTERVAL 10 MINUTE,'示范大道','教学路口','教学区',113.3250,23.1500,'预置未处理违停，用于现场演示',100,2,'approved'),
    (2,2,1,2,1,'monitor',NOW()-INTERVAL 40 DAY,'示范大道','教学路口','教学区',113.3250,23.1500,'预置逾期未处理记录，用于催缴与窗口演示',200,6,'approved'),
    (3,2,1,1,1,'monitor',NOW()-INTERVAL 30 DAY,'校园北路','教学北门','教学区',113.3230,23.1510,'预置待缴费记录，用于滞纳金演示',100,2,'approved');
INSERT IGNORE INTO intake_reviews (id,intake_id,reviewer_id,stage,outcome,notes) VALUES
    (1,1,3,'supervisor','approve','演示初审通过'),(2,1,4,'admin','approve','演示复审通过'),
    (3,2,3,'supervisor','approve','演示初审通过'),(4,2,4,'admin','approve','演示复审通过'),
    (5,3,3,'supervisor','approve','演示初审通过'),(6,3,4,'admin','approve','演示复审通过');
INSERT IGNORE INTO violations (id,violation_no,intake_id,vehicle_id,liable_owner_id,type_id,occurred_at,due_on,type_name,law_snapshot,procedure_kind,original_fine,original_points,fine,points,status) VALUES
    (1,'V-DEMO-PARK',1,1,1,1,NOW()-INTERVAL 10 MINUTE,CURRENT_DATE+INTERVAL 30 DAY,'违章停车','课程示例条款。','simple',100,2,100,2,'unprocessed'),
    (2,'V-DEMO-LIGHT',2,1,1,2,NOW()-INTERVAL 40 DAY,CURRENT_DATE-INTERVAL 10 DAY,'闯红灯','课程示例条款。','general',200,6,200,6,'unprocessed'),
    (3,'V-DEMO-FEE',3,1,1,1,NOW()-INTERVAL 30 DAY,CURRENT_DATE+INTERVAL 10 DAY,'违章停车','课程示例条款。','simple',100,2,100,2,'processed');
INSERT IGNORE INTO decisions (id,decision_no,violation_id,operator_id,channel,signature,fine_snapshot,points_snapshot,decided_at) VALUES
    (1,'D-DEMO-FEE',3,1,'online','示例车主',100,2,NOW()-INTERVAL 18 DAY);
