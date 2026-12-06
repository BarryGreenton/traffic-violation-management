export const roles = { guest: '游客', owner: '车主', officer: '交警', admin: '管理员' }
export const lawKinds = ['道路交通安全法', '地方性法规', '部门规章']
export const noticeKinds = ['新增监控设备公示', '违章高发路段提醒', '交通管制通知', '政策法规变更', '系统维护通知']
export const deviceKinds = ['电子警察', '卡口', '违停抓拍球机', '测速仪', '行车记录仪接入点']
export const vehicleKinds = ['小型汽车', '大型汽车', '摩托车', '挂车', '其他']
export const yesNo = [[true, '启用'], [false, '禁用']]
export const methods = { bank_card: '银行卡', alipay: '支付宝', wechat: '微信支付', unionpay: '云闪付' }
export const appealKinds = {
  cloned_plate: '车辆被套牌', unclear_image: '抓拍图片不清晰', signal_fault: '信号灯故障',
  emergency_vehicle: '避让特种车辆', emergency: '紧急避险', payment_not_updated: '已缴款但记录未更新', other: '其他',
}
export const workflow = {
  unprocessed: '未处理', awaiting_payment: '已处理未缴费', paid: '已缴费', appealing: '申诉中',
  appeal_accepted: '申诉成功', appeal_rejected: '申诉驳回', appeal_partial: '部分成立',
}
export const states = {
  ...workflow, ...roles, ...methods, ...appealKinds,
  submitted: '已提交', reviewing: '审核中', returned: '已退回', approved: '复审通过',
  precheck_failed: '自动预审异常', supervisor_approved: '初审通过', processed: '已处理',
  revoked: '已撤销', accepted: '成立', rejected: '不成立', partial: '部分成立',
  supplemented: '已补材料', pending: '待处理', supplement: '需补充材料', failed: '失败', done: '完成',
  refunded: '已退款', normal: '正常', fault: '故障', maintenance: '维护中', disabled: '停用',
  exception: '预审异常', queued: '待发送', sent: '已发送', approve: '通过', return: '退回',
  simple: '简易程序', general: '一般程序', motor: '机动车违法', non_motor: '非机动车违法',
  pedestrian: '行人违法', squad_lead: '中队长', brigade_lead: '大队长', assistant: '辅警',
  field: '现场执法', monitor: '非现场监控', online: '线上', window: '窗口',
  full_points: '满分学习', review: '审验学习', voluntary: '自愿学习',
  detain_license: '扣留驾驶证', detain_registration: '扣留行驶证', tow: '拖移车辆',
  supervisor: '交警初审', mock: '模拟网关', http: 'HTTPS 网关', awaiting_review: '待审核后生效',
}
export const labels = {
  id: '编号', username: '账号', role: '角色', full_name: '姓名', officer_name: '录入交警', identity_no: '证件号码',
  phone: '联系电话', email: '电子邮箱', license_no: '驾驶证号', license_class: '准驾车型', license_valid_until: '驾驶证有效期',
  address: '居住地址', points_opening: '期初记分', points: '记分', cycle_start: '记分周期开始', notify_sms: '短信通知',
  notify_app: 'APP 推送', notify_email: '邮件通知', badge_no: '警号', gender: '性别', department_id: '部门编号',
  department_name: '所属中队/大队', brigade_name: '所属大队', rank_code: '职务', enforcement_no: '执法证号',
  jurisdiction: '管辖道路', plate_no: '车牌号', plate_color: '车牌颜色', vehicle_type: '车辆类型',
  vin: '车辆识别代号 VIN', engine_no: '发动机号', model: '品牌型号', color: '车身颜色', registered_on: '注册日期',
  usage_type: '使用性质', registered_owner_name: '车主姓名', registered_owner_identity: '车主身份证号', bound_at: '绑定时间',
  bound_to: '绑定账号 ID', law_no: '法规编号', issuer: '发布机关', effective_on: '生效日期', kind: '类型',
  title: '标题', scope_text: '适用范围', article_no: '条款编号', content: '条款内容', fine_rule: '处罚标准',
  points_rule: '扣分标准', interpretation: '相关解读', announcement_no: '公告编号', region: '区域', body: '内容',
  publish_at: '发布时间', visible_from: '公示开始', expires_at: '公示截止', pinned: '置顶',
  violation_no: '违章编号', type_name: '违章类型', code: '违法代码', violation_code: '违法代码',
  original_fine: '原罚款金额', fine: '罚款金额', original_points: '原记分', status: '状态', display_status: '处理状态',
  road: '道路名称', road_position: '桩号或路口', longitude: '经度', latitude: '纬度', occurred_at: '违章时间',
  due_on: '处理截止日期', law_snapshot: '处罚依据', procedure_kind: '适用程序', description: '违章行为',
  decision_no: '处罚决定书编号', decided_at: '处理时间', citation_no: '现场文书编号', source: '违章来源',
  device_no: '设备编号', device_status: '设备状态', recorder_no: '执法记录仪号', subject_name: '当事人姓名',
  subject_identity: '当事人证件', notes: '说明或审核意见', outcome: '审核结论', stage: '审核步骤',
  reviewed_at: '审核时间', last_outcome: '最近审核结果', last_stage: '最近审核步骤', reason: '理由',
  appeal_no: '申诉单号', appeal_status: '申诉进度', adjusted_fine: '调整后罚款', adjusted_points: '调整后记分',
  action_code: '操作', created_at: '创建时间', read_at: '读取时间', method: '支付方式', order_no: '支付单号',
  amount: '金额', late_fee: '滞纳金', paid_at: '缴费时间', payment_status: '支付状态', receipt_no: '财政票据号码',
  refund_no: '退款单号', refunded: '已退金额', completed_at: '完成时间', minutes: '学习时长（分钟）',
  studied_on: '学习日期', exam_score: '考核成绩', completed: '已完成', total_minutes: '累计学习分钟数',
  full_points_required: '需参加满分学习', review_completed: '已完成审验学习', full_points_completed: '已完成满分学习',
  message: '提示', entered: '录入数量', resolved: '结案数量', maintained: '维持数量', effectiveness: '维持率（%）',
  violation_count: '违章数量', violations: '违章数量', active: '已启用', permissions: '功能权限',
  fine_min: '最少罚款', fine_max: '最多罚款', category: '类别', law_id: '法规 ID', article_id: '条款 ID',
  device_id: '监控设备 ID', type_id: '违章类型 ID', points_adjusted: '记分调整',
  calibrated_on: '校准日期', next_calibration: '下次校准日期', result: '结果', state_text: '信号灯状态',
  recorded_at: '采样时间', happened_at: '发生时间', moved_to: '拖移地点', parking_lot: '存放停车场',
  expected_return_at: '预计返还时间', notice_channel: '通知方式', event_key: '事件键', provider: '系统',
  operation: '操作类型', last_error: '最近错误', attempts: '已尝试次数', updated_at: '更新时间', batch_no: '批次编号',
  intake_id: '录入单 ID', note: '预审结果', target: '对象', occurred: '时间', occurred_time: '时间',
  period: '期间', cases: '数量', name: '名称', percent: '占比 %', unprocessed: '未处理',
  brigade: '大队', approved: '通过量', disputed: '申诉量', successful: '成立量', approval_rate: '通过率 %',
  appeal_rate: '申诉率 %', success_rate: '成立率 %', principal: '罚款收入', orders: '支付笔数',
  late_fees: '滞纳金收入', learners: '人数', enrolments: '学习记录数', exams: '考试数', passes: '通过数',
  completion_rate: '完成率 %', pass_rate: '考试通过率 %', response_body: '网关响应',
}

export function display(key, value) {
  if (value == null || value === '') return '—'
  if (typeof value === 'boolean' || ['pinned','active','completed','notify_sms','notify_app','notify_email'].includes(key)) return value ? '是' : '否'
  if (typeof value === 'object') return JSON.stringify(value)
  if (['status','display_status','appeal_status','payment_status','role','kind','method','source','procedure_kind','device_status',
    'rank_code','action_code','stage','outcome','last_stage','last_outcome','category'].includes(key)) return states[value] || String(value)
  if (/^\d{4}-\d{2}-\d{2}T/.test(String(value))) return value.replace('T', ' ').slice(0, 19)
  return String(value)
}

export function f(key, type = 'text', extra = {}) {
  return { key, label: labels[key] || key, type, ...extra }
}
export function req(key, type = 'text', extra = {}) {
  return f(key, type, { required: true, ...extra })
}
export function select(key, values, required = false, extra = {}) {
  const entries = Array.isArray(values) ? values.map((value) => Array.isArray(value) ? value : [value, value]) : Object.entries(values)
  return f(key, 'select', { required, options: [...(required ? [] : [{ value: '', label: '不限 / 未选' }]), ...entries.map(([value, label]) => ({ value, label }))], ...extra })
}
const position = [f('longitude', 'number'), f('latitude', 'number')]
const nullable = { nullable: true }
const cap = (label, key, type = 'text', extra = {}) => f(key, type, { label, ...extra })
export const vehicleFields = [
  req('plate_no'), select('plate_color', ['蓝','黄','绿','白','黑','其他'], true, { initial: '蓝' }),
  select('vehicle_type', vehicleKinds), req('vin'), f('engine_no'), f('model'), f('color'), f('registered_on','date'),
  select('usage_type', ['非营运','营运','租赁','教练','其他']), req('registered_owner_name'), req('registered_owner_identity'),
]
export const profileFields = [
  f('phone','text',nullable),f('email','text',nullable),f('address','text',nullable),
  f('notify_app','boolean'),f('notify_sms','boolean'),f('notify_email','boolean'),
]
export const passwordFields = [cap('原密码','previous','password',{required:true}),cap('新密码','password','password',{required:true})]
export const signFields = [cap('签名','signature','text',{required:true})]
export const appealFields = [select('kind', appealKinds, true), req('reason','textarea'), cap('佐证材料','upload_ids','files',{required:true})]
export const supplementFields = [req('notes','textarea'), cap('佐证材料','upload_ids','files',{required:true})]
export const reviewFields = [select('outcome', { approve: '通过', return: '退回' }, true), req('notes','textarea')]
export const appealReviewFields = [
  select('action', {start:'受理',supplement:'要求补材料',accepted:'成立',rejected:'不成立',partial:'部分成立'}, true, { label: '审核操作' }),
  req('notes','textarea'), f('fine','number',{ label:'调整后罚款（部分成立时填）' }), f('points','number',{ label:'调整后记分（部分成立时填）' }),
]
export const fieldActionFields = [
  select('kind', {detain_license:'扣留驾驶证',detain_registration:'扣留行驶证',tow:'拖移车辆'}, true),
  req('reason'),req('happened_at','datetime',{hint:'YYYY-MM-DD HH:mm:ss'}),f('expected_return_at','datetime',{hint:'扣留时填写'}),
  f('moved_to'),f('parking_lot'),f('notice_channel'),
]
export const publicFields = {
  laws: ['title','law_no','issuer','effective_on','kind','scope_text','article_no','content','fine_rule','points_rule','interpretation'],
  announcements: ['title','announcement_no','kind','region','vehicle_type','publish_at','visible_from','expires_at','pinned','body'],
}
export const catalog = {
  laws: {
    title: '交通法规', fields: [req('law_no'),req('title'),req('issuer'),req('effective_on','date'),select('kind',lawKinds,true),req('scope_text')],
    row: ['id','law_no','title','kind','effective_on'],
  },
  articles: {
    title: '法规条款', fields: [req('law_id','number'),req('article_no'),req('content','textarea'),f('fine_rule'),f('points_rule'),f('interpretation','textarea'),f('active','boolean',{initial:true})],
    row: ['id','law_id','article_no','content','active'],
  },
  types: {
    title: '违章类型', fields: [req('code'),req('name'),select('category',{motor:'机动车违法',non_motor:'非机动车违法',pedestrian:'行人违法'},true),
      req('fine_min','number'),req('fine_max','number'),req('points','number'),select('procedure_kind',{simple:'简易程序',general:'一般程序'},true),
      req('article_id','number'),f('active','boolean',{initial:true})],
    row: ['id','code','name','category','fine_min','fine_max','points','procedure_kind','active'],
  },
  devices: {
    title: '监控设备', fields: [req('device_no'),select('kind',deviceKinds,true),req('road'),f('road_position'),req('region'),...position,
      select('status',{normal:'正常',fault:'故障',maintenance:'维护中',disabled:'停用'},true)],
    row: ['id','device_no','kind','road','region','status','calibrated_on','next_calibration'],
  },
  announcements: {
    title: '公告发布', fields: [req('title'),select('kind',noticeKinds,true),f('region','text',{hint:'留空为全部地区'}),
      select('vehicle_type',vehicleKinds),req('body','textarea'),req('publish_at','datetime'),req('visible_from','datetime'),req('expires_at','datetime'),f('pinned','boolean')],
    row: publicFields.announcements,
  },
  signals: {
    title: '信号灯采样', fields: [req('road'),f('road_position'),req('recorded_at','datetime'),req('state_text')],
    row: ['id','road','road_position','recorded_at','state_text'],
  },
}

export function intakeFields(info) {
  return [
    select('type_id',(info.types || []).map((t) => [t.id, `${t.code} ${t.name} · ￥${t.fine_min}–${t.fine_max} / ${t.points} 分`]),true),
    select('source',{monitor:'电子监控',field:'现场执法'},true,{initial:'monitor'}),f('plate_no','text',{hint:'按车辆库匹配'}),
    select('plate_color',['蓝','黄','绿','白','黑','其他']),select('vehicle_type',vehicleKinds),
    f('subject_name','text',{hint:'行人或非机动车当事人'}),f('subject_identity','text',{hint:'行人或非机动车证件号'}),
    select('device_id',(info.devices || []).map((d) => [d.id,`${d.device_no} · ${d.road} · ${states[d.status]}`])),
    req('occurred_at','datetime',{ hint:'YYYY-MM-DD HH:mm:ss' }),req('road'),f('road_position'),
    req('region','text',{initial:info.region}),...position,req('description','textarea'),
    req('fine','number'),req('points','number'),f('recorder_no'),f('upload_ids','files',{label:'执法证据',required:true}),
  ]
}

export const accountFields = [
  req('username'),cap('初始密码','password','password',{required:true}),select('role',{owner:'车主',officer:'交警',admin:'管理员'},true),
]
export const ownerAdminFields = [
  req('full_name'),req('identity_no'),f('license_no'),f('license_class'),f('license_valid_until','date'),f('points_opening','number'),
  f('cycle_start','date'),...profileFields,
]
export const officerAdminFields = [
  req('full_name'),req('badge_no'),f('gender'),req('department_id','number'),select('rank_code',{officer:'民警',assistant:'辅警',squad_lead:'中队长',brigade_lead:'大队长'},true),
  f('phone'),req('enforcement_no'),f('jurisdiction'),
]
export function localTimestamp() {
  const p = (n) => String(n).padStart(2, '0')
  const n = new Date()
  return [n.getFullYear(),p(n.getMonth()+1),p(n.getDate())].join('-') + ' ' + [p(n.getHours()),p(n.getMinutes()),p(n.getSeconds())].join(':')
}
