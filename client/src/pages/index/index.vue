<template>
  <view class="workspace">
    <view class="rail">
      <view class="rail-brand">
        <view class="mark" aria-hidden="true"><view /><view /><view /></view>
        <view><text class="brand">交通违章管理</text><text class="rail-subtitle">课程设计演示系统</text></view>
      </view>
      <view class="navigation">
        <view v-for="group in navigation" :key="group.label" class="nav-group">
          <text class="nav-label">{{ group.label }}</text>
          <button v-for="item in group.items" :key="item[0]" :class="['nav-item', { selected: page === item[0] }]"
            @click="go(item[0])">{{ item[1] }}</button>
        </view>
      </view>
      <view class="rail-account">
        <view class="row between">
          <view class="identity"><text>{{ account?.username || '游客' }}</text><text class="rail-subtitle">{{ roles[role] }}</text></view>
          <button v-if="account" class="btn light" @click="logout">退出</button>
          <button v-else class="btn light" @click="go('login')">登录</button>
        </view>
        <button class="server-link" @click="go('connection')">连接设置</button>
      </view>
    </view>

    <view class="content stack">
      <view class="page-header">
        <view class="header-content">
          <text class="page-title">{{ current.title }}</text>
          <text v-if="current.description" class="page-description">{{ current.description }}</text>
        </view>
        <button v-if="page !== 'login' && page !== 'connection'" class="btn header-btn" :disabled="busy" @click="load()">刷新数据</button>
      </view>
      <text v-if="!connected && page !== 'connection'" class="notice">请在「连接设置」填写电脑的局域网地址，例如 http://192.168.1.8:8000。</text>
      <text v-if="error" class="notice error" role="alert">{{ error }}</text>
      <text v-if="success" class="notice" role="status">{{ success }}</text>
      <text v-if="busy && !form" class="caption">读取中…</text>

      <view v-if="page === 'login'" class="login-panel">
        <FormPanel title="登录演示账号" :fields="loginFields" :submitting="busy" submit-label="登录" @submit="login" />
        <view class="card stack">
          <text class="heading">本地演示账号</text>
          <text class="caption">统一初始密码 Demo12345，可在个人设置中修改。</text>
          <view v-for="line in demoAccounts" :key="line[0]" class="row between"><text class="mono">{{ line[0] }}</text><text>{{ line[1] }}</text></view>
        </view>
      </view>
      <FormPanel v-if="page === 'connection'" title="后端连接" :fields="connectionFields" :initial="connectionInitial"
        :submitting="busy" submit-label="保存并测试" @submit="saveConnection" />

      <FormPanel v-if="filtersForPage.length" :key="page + ':filters'" :fields="filtersForPage"
        :initial="filters" submit-label="筛选" :submitting="busy" clearable @clear="filter({})" @submit="filter" />

      <view v-if="topActions.length" class="row">
        <button v-for="action in topActions" :key="action.label" :class="['btn',action.primary ? 'primary' : '']"
          :disabled="busy" @click="action.run()">{{ action.label }}</button>
      </view>

      <FormPanel v-if="form" :key="form.key" :title="form.title" :fields="form.fields" :initial="form.data"
        :submit-label="form.label || '保存'" :location="form.location" :submitting="busy" closable
        @close="form = null" @submit="submitForm" />

      <DetailPanel v-if="detail" :item="detail.data" :title="detail.title" :fields="detail.fields"
        :files="detail.files" :groups="detail.groups" :actions="detail.actions" @close="detail = null" @file="attachment" />

      <view v-if="page === 'ownerProfile' || page === 'officerProfile'" class="card overview">
        <view v-for="key in profileSummary" :key="key" class="overview-pair">
          <text class="caption">{{ labels[key] }}</text><text>{{ display(key, data?.[key]) }}</text>
        </view>
      </view>
      <view v-if="page === 'learning' && data" class="card stack">
        <text class="notice">{{ data.message }}</text>
        <view class="overview">
          <view v-for="key in learningSummary" :key="key" class="overview-pair">
            <text class="caption">{{ labels[key] }}</text><text>{{ display(key, data[key]) }}</text>
          </view>
        </view>
      </view>
      <view v-if="page === 'officerStats' && data" class="card overview">
        <view v-for="key in Object.keys(data.personal)" :key="key" class="overview-pair">
          <text class="caption">{{ labels[key] }}</text><text>{{ display(key, data.personal[key]) }}</text>
        </view>
      </view>
      <view v-if="page === 'integrations' && data" class="notice">当前外部对接模式：{{ states[data.mode] || data.mode }}</view>
      <ReportPanel v-if="page === 'reports' && data" :data="data" @location="openMap" />
      <RecordList v-if="current.rows && !busy" :items="records" :fields="current.rows" :title-key="current.key"
        :status-key="current.status" :clickable="current.clickable !== false" :action="current.action"
        @select="openRecord" />
      <view v-if="current.pageSize && (pageNumber > 1 || records.length >= current.pageSize)" class="row">
        <button class="btn" :disabled="pageNumber <= 1 || busy" @click="step(-1)">上一页</button>
        <text class="caption">第 {{ pageNumber }} 页</text>
        <button class="btn" :disabled="records.length < current.pageSize || busy" @click="step(1)">下一页</button>
      </view>
    </view>
  </view>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { api, openFile, query, serverUrl, storage } from '../../api'
import {
  accountFields, appealFields, appealReviewFields, catalog, display, f, fieldActionFields, intakeFields, labels,
  lawKinds, localTimestamp, methods, noticeKinds, officerAdminFields, ownerAdminFields, passwordFields, profileFields,
  publicFields, req, reviewFields, roles, select, signFields, states, supplementFields, vehicleFields, workflow, yesNo,
} from '../../model'
import DetailPanel from '../../components/DetailPanel.vue'
import FormPanel from '../../components/FormPanel.vue'
import RecordList from '../../components/RecordList.vue'
import ReportPanel from '../../components/ReportPanel.vue'

const loginFields = [req('username'), req('password', 'password', { label: '密码' })]
const connectionFields = [f('origin','text',{label:'后端地址',hint:'例如 http://192.168.1.8:8000，网页同源可以留空'})]
const demoAccounts = [['owner','车主'],['owner2','另一车主（权限验证）'],['officer','交警'],['supervisor','中队长'],['admin','管理员']]
const caseFields = ['violation_no','plate_no','plate_color','vehicle_type','violation_code','type_name','occurred_at','road','road_position',
  'region','longitude','latitude','description','source','fine','points','display_status','payment_status','appeal_status','due_on','law_snapshot','decision_no']
const intakeDetailFields = ['id','officer_name','plate_no','plate_color','vehicle_type','code','type_name','source','status','last_stage','last_outcome',
  'occurred_at','road','road_position','region','longitude','latitude','subject_name','description','device_no','device_status','fine','points','recorder_no','violation_no','decision_no']
const appealDetailFields = ['id','appeal_no','kind','reason','status','adjusted_fine','adjusted_points','created_at']
const paymentFields = ['order_no','decision_no','method','status','fine','late_fee','amount','refunded','paid_at','receipt_no']
const vehicleKeys = ['id',...vehicleFields.map((field) => field.key),'bound_at','bound_to']
const profileSummary = computed(() => page.value === 'ownerProfile'
  ? ['full_name','identity_no','license_no','license_class','license_valid_until','cycle_start','points','phone','email','address','notify_app','notify_email','notify_sms']
  : ['full_name','badge_no','gender','department_name','brigade_name','rank_code','enforcement_no','phone','region','jurisdiction'])
const learningSummary = ['points','total_minutes','full_points_required','full_points_completed','review_completed']
const dateFilters = [{ ...f('start','date'),label:'起始日期' },{ ...f('end','date'),label:'结束日期' }]
const configs = {
  login: {title:'用户登录',description:'登录后打开对应的车主、交警或管理员工作台。'},
  connection: {title:'连接设置',description:'PC 使用同源访问。手机与电脑在同一局域网时，填写电脑的 IP 和后端端口。'},
  laws: {title:'交通法规',description:'按法规类型和关键词查询公开条款。',url:'/api/public/laws',key:'title',rows:['law_no','kind','article_no','effective_on'],
    filters:[select('kind',lawKinds),f('keyword','text',{label:'关键词'})],pageSize:30},
  notices: {title:'违章公告',description:'查询设备公示、道路管制和政策变更。',url:'/api/public/announcements',key:'title',
    rows:['kind','region','publish_at','expires_at'],filters:[select('kind',noticeKinds),f('region')],pageSize:30},
  messages: {title:'消息中心',url:'/api/me/notifications',key:'title',rows:['body','created_at','read_at'],action:'查看并设为已读'},
  accountPassword: {title:'登录密码',description:'修改后，系统将要求重新登录。'},
  ownerProfile: {title:'车主档案',url:'/api/owner/profile',description:'查看驾驶证和当前记分，设置联系方式和消息偏好。'},
  ownerVehicles: {title:'我的车辆',url:'/api/owner/vehicles',key:'plate_no',rows:['plate_color','vehicle_type','vin','usage_type','bound_at']},
  ownerCases: {title:'违章查询与处理',url:'/api/owner/violations',key:'violation_no',status:'display_status',
    rows:['plate_no','type_name','occurred_at','road','fine','points'],filters:[f('plate_no'),...dateFilters,select('status',workflow),f('decision_no')],pageSize:30},
  payments: {title:'缴费与凭证',url:'/api/owner/payments',key:'order_no',status:'status',rows:['decision_no','amount','method','receipt_no']},
  ownerAppeals: {title:'我的申诉',url:'/api/owner/appeals',key:'appeal_no',status:'status',rows:['violation_no','kind','created_at']},
  learning: {title:'学习教育',url:'/api/owner/learning',key:'title',rows:['kind','studied_on','minutes','exam_score','completed'],sub:'records',clickable:false},
  officerProfile: {title:'交警档案',url:'/api/officer/profile'},
  officerIntakes: {title:'违章录入与现场执法',url:'/api/officer/intakes',key:'type_name',status:'status',rows:['id','plate_no','occurred_at','road','source','last_stage']},
  supervisorReview: {title:'上级初审',url:'/api/officer/reviews',key:'type_name',status:'status',rows:['id','plate_no','officer_name','description','device_status']},
  officerAppeals: {title:'违章申诉复核',url:'/api/officer/appeals',key:'appeal_no',status:'status',rows:['violation_no','kind','road','created_at']},
  officerStats: {title:'执法统计',url:'/api/officer/statistics',key:'full_name',sub:'members',rows:['department_name','entered','resolved'],clickable:false},
  window: {title:'窗口违章处理',url:'/api/window/violations',key:'violation_no',status:'display_status',rows:['plate_no','type_name','fine','points'],
    filters:[f('query','text',{label:'违章编号、决定书编号或车牌'})]},
  adminAccounts: {title:'系统用户',url:'/api/admin/accounts',key:'username',rows:['role','full_name','department_name','active','violations'],
    filters:[select('role_code',{owner:'车主',officer:'交警',admin:'管理员'},false,{label:'角色'}),select('active',yesNo),...dateFilters,
      f('department_id','number'),f('enforcement_no'),f('min_violations','number',{label:'最低违章次数'})],pageSize:50},
  adminVehicles: {title:'车辆管理',url:'/api/admin/vehicles',key:'plate_no',rows:['id','plate_color','vehicle_type','vin','usage_type','bound_to'],
    filters:[f('keyword','text',{label:'车牌或 VIN'})],pageSize:50},
  adminIntakes: {title:'执法录入复审',url:'/api/admin/intakes',key:'type_name',status:'status',rows:['id','plate_no','officer_name','device_status','last_stage','last_outcome']},
  imports: {title:'监控数据批量导入',url:'/api/admin/imports',key:'batch_no',status:'status',rows:['id','intake_id','note','created_at']},
  integrations: {title:'外部对接事件',url:'/api/admin/integrations',sub:'events',key:'event_key',status:'status',rows:['provider','operation','attempts','last_error','updated_at']},
  audit: {title:'登录与操作日志',url:'/api/admin/logs',key:'action_code',rows:['username','target','result','occurred_at'],
    filters:[select('kind',{all:'全部',login:'登录日志',operation:'操作审计'},false,{label:'日志类别'})],pageSize:50},
  reports: {title:'全局数据分析',url:'/api/admin/reports',description:'按日期、区域、违章类型筛选，并导出同一口径的报表。',
    filters:[...dateFilters,f('region'),f('type_id','number'),select('grain',{day:'按日',week:'按周',month:'按月',year:'按年'},false,{label:'趋势周期'})]},
}
for (const [key, spec] of Object.entries(catalog)) configs['catalog_' + key] = {
  title: spec.title, url: '/api/admin/catalog/' + key, key: spec.row.find((field) => !['id','law_id'].includes(field)),
  rows: spec.row, pageSize:50,
}

const account = ref(null), page = ref('notices'), data = ref(null), filters = ref({}), pageNumber = ref(1)
const busy = ref(false), error = ref(''), success = ref(''), detail = ref(null), form = ref(null)
const officerInfo = ref(null), connected = ref(false)
const connectionInitial = ref({})
let epoch = 0, formKey = 0, qrDecision = ''
const role = computed(() => account.value?.role || 'guest')
const current = computed(() => configs[page.value])
const records = computed(() => current.value.sub ? data.value?.[current.value.sub] || [] : Array.isArray(data.value) ? data.value : [])
const filtersForPage = computed(() => current.value.filters || [])
const allows = (key) => !account.value?.permissions || account.value.permissions.includes(key)
const nav = (label, keys) => ({label,items:keys.map((key) => [key,configs[key].title])})
const navigation = computed(() => {
  const result = [nav('公开查询',['notices','laws'])]
  if (role.value === 'owner' && allows('owner.service')) result.unshift(nav('车主服务',['ownerCases','ownerVehicles','payments','ownerAppeals','learning','ownerProfile']))
  if (role.value === 'officer') {
    const keys = allows('officer.enforcement') ? ['officerIntakes','officerAppeals','officerStats','officerProfile'] : []
    if (['squad_lead','brigade_lead'].includes(officerInfo.value?.rank_code)) keys.splice(1,0,'supervisorReview')
    if (allows('window.service')) keys.push('window')
    if (keys.length) result.unshift(nav('执法业务',keys))
  }
  if (role.value === 'admin') {
    const workloads = [
      ['业务审核','admin.intakes',['adminIntakes','imports']],
      ['数据管理','admin.accounts',['adminAccounts','adminVehicles','audit']],
      ['基础配置','admin.catalog',Object.keys(catalog).map((key) => 'catalog_' + key)],
      ['统计报表','admin.statistics',['reports']], ['对接维护','admin.integrations',['integrations']],
      ['便民业务','window.service',['window']],
    ]
    result.unshift(...workloads.filter(([, permission]) => allows(permission)).map(([name,,keys]) => nav(name,keys)))
  }
  if (account.value) result.push(nav('个人设置',['messages','accountPassword']))
  return result
})

function defaultPage() {
  if (role.value === 'owner' && allows('owner.service')) return 'ownerCases'
  if (role.value === 'officer' && allows('officer.enforcement')) return 'officerIntakes'
  if (role.value === 'admin') return navigation.value[0].items[0][0]
  return 'notices'
}
function stopMessages() { error.value = ''; success.value = '' }
function change(key, starting = {}) {
  page.value = key
  data.value = null
  filters.value = starting
  pageNumber.value = 1
  form.value = null
  detail.value = null
}
function go(key, starting = {}) {
  ++epoch
  busy.value = false
  stopMessages()
  change(key, starting)
  if (key === 'connection') connectionInitial.value = { origin: serverUrl() }
  if (key === 'accountPassword') showForm('修改密码',passwordFields,{},async (values) => {
    await api('/api/me/password','PUT',values)
    storage.remove('trafficToken')
    account.value = null
    change('login')
    return '密码已更新。请用新密码登录。'
  })
  return load()
}
function getQuery() {
  return query({ ...filters.value, ...(current.value.pageSize ? {page:pageNumber.value} : {}) })
}
async function load() {
  const url = current.value.url
  if (!url || !connected.value) return
  const seq = ++epoch
  const params = getQuery()
  busy.value = true
  error.value = ''
  try {
    const result = await api(url + params)
    if (seq === epoch) data.value = result
  } catch (problem) {
    if (seq === epoch) error.value = problem.message
  } finally {
    if (seq === epoch) busy.value = false
  }
}
function filter(values) { filters.value = values; pageNumber.value = 1; detail.value = null; return load() }
function step(amount) { pageNumber.value += amount; detail.value = null; return load() }
async function connect() {
  try {
    await api('/api/health')
    connected.value = true
    if (storage.get('trafficToken')) {
      try {
        account.value = await api('/api/me')
        await loadOfficer()
      } catch { storage.remove('trafficToken'); account.value = null }
    }
  } catch (e) { connected.value = false; error.value = e.message; throw e }
}
async function loadOfficer() {
  if (role.value === 'officer' && allows('officer.enforcement')) officerInfo.value = await api('/api/officer/profile')
  else officerInfo.value = null
}
onLoad(async (params) => {
  qrDecision = params?.decision || ''
  connectionInitial.value = {origin:serverUrl()}
  try {
    await connect()
    const next = qrDecision ? (role.value === 'owner' ? 'ownerCases' : 'login') : defaultPage()
    await go(next, qrDecision && next === 'ownerCases' ? {decision_no:qrDecision} : {})
  } catch { change('connection') }
})
async function saveConnection(values) {
  try {
    stopMessages()
    const origin = (values.origin || '').replace(/\/$/,'')
    if (origin && !/^https?:\/\/[a-zA-Z0-9.\-:[\]]+$/.test(origin)) throw new Error('请输入完整的 HTTP(S) 服务地址，不含路径')
    if (origin !== serverUrl()) {
      storage.remove('trafficToken')
      account.value = null
    }
    if (origin) storage.set('trafficServer',origin)
    else storage.remove('trafficServer')
    await connect()
    await go(qrDecision ? 'login' : defaultPage())
    success.value = '后端连接成功。'
  } catch (e) { error.value = e.message }
}
async function login(values) {
  stopMessages()
  busy.value = true
  try {
    const result = await api('/api/login','POST',values)
    storage.set('trafficToken',result.token)
    account.value = result.account
    await loadOfficer()
    await go(defaultPage(),qrDecision && role.value === 'owner' ? {decision_no:qrDecision} : {})
    qrDecision = ''
  } catch (problem) { error.value = problem.message }
  finally { busy.value = false }
}
async function logout() {
  try { await api('/api/logout','POST') } catch { /* 本机仍须清除旧会话 */ }
  storage.remove('trafficToken')
  account.value = null
  await go('notices')
}

const act = (label, run, primary = false) => ({label,run,primary})
const group = (label, rows, fields) => ({label,rows,fields})
function showForm(title, fields, initial, save, options = {}) {
  form.value = { key:++formKey,title,fields,data:initial,save,...options }
  stopMessages()
  // 表单位于列表上方，移动端回到操作区。
  uni.pageScrollTo({scrollTop:0,duration:180})
}
function showDetail(title, item, fields, actions = [], groups = [], files = []) {
  detail.value = {title,data:item,fields,actions,groups,files}
  uni.pageScrollTo({scrollTop:0,duration:180})
}
async function submitForm(values) {
  const present = form.value
  if (!present || busy.value) return
  busy.value = true
  stopMessages()
  try {
    const outcome = await present.save(values)
    if (form.value === present) form.value = null
    detail.value = null
    await load()
    success.value = outcome || '操作已保存。'
  } catch (problem) { error.value = problem.message; uni.pageScrollTo({scrollTop:0,duration:150}) }
  finally { busy.value = false }
}
function edit(title, fields, starting, url, method = 'POST', options = {}) {
  showForm(title,fields,starting,async (values) => {
    const response = await api(url,method,values)
    return options.message?.(response)
  },options)
}
async function run(method, url, values, notice, ask) {
  if (ask) {
    const confirmed = await new Promise((resolve) => uni.showModal({title:'确认操作',content:ask,success:({confirm})=>resolve(confirm),fail:()=>resolve(false)}))
    if (!confirmed) return
  }
  stopMessages()
  try { await api(url,method,values); detail.value = null; await load(); success.value = notice || '操作已保存。' }
  catch (problem) { error.value = problem.message }
}
async function openDocument(path, name, mime) {
  stopMessages()
  try { await openFile(path,name,mime) } catch (problem) { error.value = problem.message }
}
const attachment = (file) => openDocument('/api/files/' + file.id,file.original_name,file.mime)
function openMap(record) {
  const latitude = Number(record.latitude), longitude = Number(record.longitude)
  if (record.latitude == null || record.longitude == null || !Number.isFinite(latitude) || !Number.isFinite(longitude)) {
    error.value = '这条记录没有定位坐标'
    return
  }
  uni.openLocation({latitude,longitude,name:record.road || '违章地点',address:record.road_position || record.region,
    fail:()=>uni.showModal({title:record.road || '违章地点',content:`纬度 ${latitude}，经度 ${longitude}`,showCancel:false})})
}

const topActions = computed(() => {
  const result = []
  const name = page.value
  if (name === 'ownerProfile' && data.value) result.push(act('修改联系方式与通知偏好',()=>edit('修改车主档案',profileFields,data.value,'/api/owner/profile','PATCH'),true))
  if (name === 'ownerVehicles') result.push(act('绑定车辆',()=>edit('绑定非营运车辆',vehicleFields,{},'/api/owner/vehicles'),true))
  if (name === 'officerProfile' && data.value) result.push(act('修改个人档案',()=>edit('修改交警档案',[f('phone','text',{nullable:true}),f('gender','text',{nullable:true})],data.value,'/api/officer/profile','PATCH'),true))
  if (name === 'officerIntakes') result.push(act('录入违章',()=>editIntake(),true))
  if (name === 'learning') result.push(act('同步车管所学习记录',()=>run('POST','/api/owner/learning/sync',{},'学习记录已同步。'),true))
  if (name === 'adminAccounts') {
    for (const createRole of ['owner','officer','admin']) result.push(act('新建' + roles[createRole],()=>createAccount(createRole),createRole==='owner'))
    result.push(act('部门编号',()=>listDepartments()))
    result.push(act('批量催缴',()=>edit('向长期未处理的车主发送提醒',[
      req('overdue_days','number',{label:'至少逾期天数'}),req('body','textarea'),
    ],{overdue_days:0,body:'请及时查询并处理逾期违章。'},'/api/admin/reminders','POST',{message:(r)=>`已生成提醒，覆盖 ${r.recipients} 个账号。`})))
  }
  if (name === 'adminVehicles') result.push(act('登记车辆',()=>edit('登记车辆',vehicleFields,{},'/api/admin/vehicles'),true))
  if (name.startsWith('catalog_')) {
    const key = name.slice(8)
    result.push(act('新增' + catalog[key].title,()=>edit('新增' + catalog[key].title,catalog[key].fields,{},current.value.url),true))
  }
  if (name === 'reports') {
    result.push(act('下载 Excel',()=>openDocument('/api/admin/reports/export/xlsx' + getQuery(),'交通违章统计.xlsx')))
    result.push(act('下载 PDF',()=>openDocument('/api/admin/reports/export/pdf' + getQuery(),'交通违章统计.pdf')))
  }
  if (name === 'imports') result.push(act('导入监控数据',()=>createBatch(),true))
  return result
})

async function editIntake(item) {
  try {
    const info = await api('/api/officer/catalog')
    edit(item ? '修正后重新提交' : '录入违章',intakeFields(info),item || {occurred_at:localTimestamp()},
      '/api/officer/intakes' + (item ? '/' + item.id : ''),item ? 'PUT' : 'POST',{location:true,message:(r)=>`录入单 #${r.id} 等待上级审核。`})
  } catch (problem) { error.value = problem.message }
}
function createAccount(createRole) {
  const profile = createRole === 'owner' ? ownerAdminFields : createRole === 'officer' ? officerAdminFields : []
  showForm('新建' + roles[createRole] + '账号', [
    ...accountFields.filter((item)=>item.key!=='role'), ...profile,
  ], {}, async ({username,password,...fields}) => {
    const result = await api('/api/admin/accounts','POST',{username,password,role:createRole,...(profile.length ? {profile:fields} : {})})
    return '已创建账号 #' + result.id
  })
}
async function listDepartments() {
  try {
    const items = await api('/api/admin/departments')
    showDetail('部门编号与辖区',{},[],[],[group('部门',items,['id','name','region'])])
  } catch (problem) { error.value = problem.message }
}
function createBatch() {
  showForm('导入监控数据',[
    req('officer_id','number',{label:'归属交警账号 ID',hint:'演示交警 ID 为 2'}),
    req('records','json',{label:'抓拍 JSON 数组',hint:'参见 README 的导入示例'}),
    f('upload_ids','files',{label:'默认抓拍附件'}),
  ],{officer_id:2},async ({officer_id,records,upload_ids}) => {
    if (!Array.isArray(records)) throw new Error('批次内容必须是 JSON 数组')
    const answer = await api('/api/admin/imports','POST',{officer_id,records:records.map((r)=>({...r,upload_ids:r.upload_ids || upload_ids}))})
    return `批次 ${answer.batch_no}，通过预审 ${answer.items.filter((item)=>item.status==='accepted').length} 条。`
  })
}

async function openRecord(row) {
  stopMessages()
  try {
    const name = page.value
    if (name === 'laws' || name === 'notices') {
      showDetail(row.title,row,publicFields[name==='laws'?'laws':'announcements'])
      return
    }
    if (name === 'messages') {
      if (!row.read_at) await api('/api/me/notifications/' + row.id,'PUT',{})
      showDetail(row.title,row,['body','created_at'])
      await load()
    } else if (name === 'ownerVehicles') {
      showDetail(row.plate_no,row,vehicleKeys.filter((key)=>key!=='bound_to'),[
        act('解除绑定',()=>run('DELETE','/api/owner/vehicles/' + row.id,undefined,'已解除绑定。','解除后将无法通过该车辆查询违章。')),
      ])
    } else if (name === 'ownerCases') await viewOwnerCase(row)
    else if (name === 'payments') showDetail(row.order_no,row,paymentFields,row.receipt_no
      ? [act('下载电子缴款凭证',()=>openDocument('/api/owner/payments/' + row.id + '/receipt',row.order_no + '.pdf'),true)] : [])
    else if (name === 'ownerAppeals' || name === 'officerAppeals') await viewAppeal(row,name === 'officerAppeals')
    else if (['officerIntakes','supervisorReview','adminIntakes'].includes(name)) await viewIntake(row,name)
    else if (name === 'window') viewWindow(row)
    else if (name === 'adminAccounts') await viewAccount(row)
    else if (name === 'adminVehicles') viewVehicle(row)
    else if (name.startsWith('catalog_')) viewCatalog(row,name.slice(8))
    else if (name === 'imports') showDetail(row.batch_no,row,['id','status','note','intake_id','created_at','payload'],row.status === 'exception'
      ? [act('修正并重新预审',()=>showForm('人工复核抓拍数据',[req('payload','json',{label:'更正后的 JSON'})],{payload:row.payload},async (v)=>{
        const result = await api('/api/admin/imports/' + row.id,'PUT',v.payload)
        return result.status === 'accepted' ? '通过预审，等待上级审核。' : '仍未通过预审。' + (result.note || '')
      }),true)] : [])
    else if (name === 'integrations') showDetail(row.event_key,row,['provider','operation','status','attempts','last_error','updated_at','response_body'],
      row.status === 'failed' ? [act('重试对接',()=>run('POST','/api/admin/integrations/' + row.id + '/retry',{}),true)] : [])
    else if (name === 'audit') showDetail('审计记录 #' + row.id,row,['username','action_code','target','result','details','occurred_at'])
  } catch (problem) { error.value = problem.message }
}

async function viewOwnerCase(row) {
  const base = '/api/owner/violations/' + row.id, item = await api(base)
  const actions = [act('查看地图位置',()=>openMap(item))]
  const pending = ['pending','reviewing','supplement'].includes(item.appeal_status)
  if (item.status === 'unprocessed' && !pending) {
    const eligible = item.source === 'monitor' && item.procedure_kind === 'simple' &&
      Number(item.fine) <= 200 && Number(item.points) <= 3 && item.due_on >= localTimestamp().slice(0,10)
    if (eligible) actions.push(act('签署并确认处理',()=>edit('签署电子处罚决定书',signFields,{},base+'/confirm','POST',{
      message:(r)=>'已生成处罚决定书 ' + r.decision_no,
    }),true))
    else actions.push(act('查看窗口处理提示',()=>uni.showModal({title:'请到交警大队窗口',content:'此违章的处罚程序、处理时限或处罚分值需要窗口处理。',showCancel:false})))
  }
  if (item.decision_no) actions.push(act('下载处罚决定书',()=>openDocument(base + '/decision',item.decision_no + '.pdf')))
  if (item.status === 'processed' && !pending && !['paid','pending'].includes(item.payment_status)) actions.push(act('查看金额并缴费',async ()=>{
    try {
      const quote = await api(base + '/quote')
      edit(`${quote.decision_no}　罚款 ￥${quote.fine}　滞纳金 ￥${quote.late_fee}　合计 ￥${quote.amount}`,
        [select('method',methods,true)],{},base+'/pay','POST',{message:()=> '缴费订单已提交。请稍后到「缴费与凭证」刷新查看。'})
    } catch (problem) { error.value = problem.message }
  },true))
  if (item.status !== 'revoked' && !pending && item.payment_status !== 'pending') {
    actions.push(act('提交申诉',()=>edit('提交违章申诉',appealFields,{},base+'/appeals','POST',{
      message:(result)=>'申诉单号 ' + result.appeal_no + '，等待审核。',
    })))
  }
  showDetail(item.violation_no,item,caseFields,actions,[],item.evidence)
}
async function viewAppeal(row, police) {
  const base = (police ? '/api/officer/appeals/' : '/api/owner/appeals/') + row.id
  const item = await api(base), actions = []
  if (police && ['pending','reviewing'].includes(item.status)) actions.push(act('录入复核意见',()=>edit('审核申诉',appealReviewFields,{},base),true))
  if (!police && item.status === 'supplement') actions.push(act('补交材料',()=>edit('补充申诉材料',supplementFields,{},base+'/supplement'),true))
  const groups = [
    group('处理记录',item.actions,['action_code','notes','created_at']),
    group('退款记录',item.refunds,['refund_no','amount','status','completed_at']),
  ]
  if (police) groups.push(
    group('原始违章',[item.violation],['violation_no','occurred_at','road','road_position','description','law_snapshot','fine','points']),
    group('设备校准',item.calibrations,['calibrated_on','next_calibration','result']),
    group('路口信号灯记录',item.signals,['road','road_position','recorded_at','state_text']),
  )
  showDetail(item.appeal_no,item,appealDetailFields,actions,groups,[...(item.evidence || []),...(item.original_evidence || [])])
}
async function viewIntake(row,name) {
  const base = current.value.url + '/' + row.id, item = await api(base), actions = []
  if (name === 'officerIntakes') {
    if (item.status === 'returned') actions.push(act('修正并重提',()=>editIntake(item),true))
    if (item.source === 'field') {
      if (item.status !== 'returned' && item.procedure_kind === 'simple' && !item.citation_no && !item.decision_no) {
        actions.push(act('签署现场决定书',()=>edit('签署现场简易程序决定书',signFields,{},base+'/citation'),true))
      }
      if (item.citation_no || item.decision_no) actions.push(act('打印或保存现场决定书',()=>openDocument(base+'/citation',(item.citation_no || item.decision_no)+'.pdf')))
      actions.push(act('登记扣留或拖移',()=>edit('登记现场措施',fieldActionFields,{happened_at:localTimestamp()},base+'/actions')))
    }
  }
  if (name === 'supervisorReview' || (name === 'adminIntakes' && item.status === 'submitted' && item.last_stage === 'supervisor' && item.last_outcome === 'approve')) {
    actions.push(act(name === 'supervisorReview' ? '录入初审意见' : '录入复审意见',()=>edit('审核违章录入单',reviewFields,{},base,'POST',{
      message:(r)=>r.violation_no ? '已生成正式违章 ' + r.violation_no : display('status',r.status),
    }),true))
  }
  showDetail('录入单 #' + item.id,item,intakeDetailFields,actions,[
    group('审核记录',item.reviews,['stage','outcome','notes','reviewed_at']),
    group('现场措施',item.field_actions,['kind','reason','happened_at','expected_return_at','moved_to','parking_lot','notice_channel','recorder_no']),
  ],item.evidence)
}
function viewWindow(row) {
  const actions = []
  if (row.status === 'unprocessed' && !['pending','reviewing','supplement'].includes(row.appeal_status)) {
    actions.push(act('窗口确认处罚',()=>edit('窗口出具处罚决定书',signFields,{},'/api/window/violations/' + row.id + '/confirm'),true))
  }
  if (role.value==='admin' && allows('admin.integrations')) {
    actions.push(act('查法院案件状态',()=>run('POST','/api/admin/court/' + row.id,{action:'case_status'},'已提交查询，可到外部对接事件查看。')))
    actions.push(act('移送法院登记',()=>edit('发送法院案件事件',[req('reason')],{},'/api/admin/court/' + row.id,'POST',{
      message:()=> '已登记移送请求，请在外部对接事件查看结果。',
    })))
  }
  showDetail(row.violation_no,row,caseFields,actions)
}
async function viewAccount(row) {
  const base = '/api/admin/accounts/' + row.id, item = await api(base)
  const canEdit = item.id !== account.value?.id && (item.role !== 'admin' || !account.value?.permissions)
  const profile = item.role === 'owner' ? ownerAdminFields : item.role === 'officer' ? officerAdminFields : []
  const actions = []
  if (profile.length && canEdit) actions.push(act('编辑档案',()=>showForm('编辑角色档案',profile,item.profile || {},async (v)=>{
    await api(base,'PATCH',{profile:v})
  }),true))
  if (canEdit) {
    actions.push(act(item.active ? '禁用账号' : '启用账号',()=>run('PATCH',base,{active:!item.active},'账号状态已更新。','提交后会清除该账号的现有登录。')))
    actions.push(act('重置密码',()=>edit('重置密码',[req('password','password',{label:'新密码'})],{},base+'/password','PUT')))
    actions.push(act('设置权限',()=>edit('设置功能权限',[req('permissions','json',{
      hint:'null 使用角色默认权限，[] 清空权限。有效编码见 README。',
    })],{permissions:item.permissions ?? 'null'},base,'PATCH')))
  }
  showDetail(item.username,item,['id','role','active','permissions','created_at'],actions,profile.length ? [
    group('角色档案',[item.profile],profile.map((field)=>field.key)),
  ]:[])
}
function viewVehicle(row) {
  const base = '/api/admin/vehicles/' + row.id
  const actions = [act('编辑登记资料',()=>edit('编辑车辆',vehicleFields,row,base,'PUT'),true)]
  if (row.bound_to) actions.push(act('解除账户绑定',()=>showForm('解除车辆绑定',[req('owner_id','number',{label:'绑定的车主账号 ID'})],{
    owner_id:Number(row.bound_to.split(',')[0]),
  },async ({owner_id})=>{await api(base+'/bindings/'+owner_id,'DELETE')})))
  showDetail(row.plate_no,row,vehicleKeys,actions)
}
function viewCatalog(row, key) {
  const spec = catalog[key], base = '/api/admin/catalog/' + key + '/' + row.id
  const actions = [act('编辑',()=>edit('编辑' + spec.title,spec.fields,row,base,'PUT'),true)]
  if (key === 'devices') {
    const calibration = '/api/admin/devices/' + row.id + '/calibrations'
    actions.push(act('登记校准',()=>edit('登记设备校准',[req('calibrated_on','date'),f('next_calibration','date'),req('result')],{},calibration)))
    actions.push(act('校准历史',async ()=>{
      try { showDetail(row.device_no,row,spec.row,actions,[group('校准历史',await api(calibration),['calibrated_on','next_calibration','result'])]) }
      catch (problem) { error.value = problem.message }
    }))
  }
  showDetail(row[configs[page.value].key] || spec.title,row,Array.from(new Set([...spec.row,...spec.fields.map((field)=>field.key)])),actions)
}
</script>

<style scoped>
.workspace { min-height: 100vh; display: grid; grid-template-columns: 235px minmax(0, 1fr); align-items: start; }
.rail { min-height: 100vh; max-height: 100vh; overflow: auto; position: sticky; top: 0; background: #15343c; color: #f3f7f7; display: flex; flex-direction: column; padding: 21px 14px 14px; }
.rail-brand { display: flex; align-items: center; gap: 11px; padding: 0 7px 17px; border-bottom: 1px solid #32515a; }
.mark { background: #a8d9c7; border-radius: 10px; width: 39px; height: 41px; display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 4px; }
.mark view { width: 17px; height: 2px; border-radius: 1px; background: #214853; transform: rotate(-18deg); }
.mark view:first-child { width: 12px; }
.brand { font-size: 16px; font-weight: 750; display: block; letter-spacing: .025em; }
.rail-subtitle { color: #afc7ca; font-size: 11px; display: block; line-height: 18px; }
.identity { min-width: 0; word-break: break-word; }
.navigation { padding: 12px 0; display: flex; flex-direction: column; gap: 12px; flex: 1; }
.nav-label { display: block; color: #b6cdce; padding: 4px 10px; font-size: 11px; }
.nav-item { width: 100%; text-align: left; color: #e2edee; background: transparent; padding: 2px 9px; font-size: 13px; border-radius: 7px; border: 1px solid transparent; line-height: 29px; margin-top: 2px; }
.nav-item.selected { color: #e7fff2; background: #285c5f; border-color: #397572; font-weight: 700; }
.rail-account { padding: 11px 6px 5px; border-top: 1px solid #32515a; }
.server-link { margin-top: 6px; padding: 0 8px; font-size: 12px; color: #c2dada; background: transparent; line-height: 27px; text-align: left; }
.content { width: 100%; max-width: 1450px; padding: 27px 27px 45px; }
.page-header { display: flex; justify-content: space-between; align-items: center; gap: 15px; background: #e1edeb; border: 1px solid #d5e5e4; border-radius: 13px; padding: 22px; }
.page-title { display: block; font-size: 27px; font-weight: 800; line-height: 1.32; color: #163841; }
.page-description { display: block; margin-top: 7px; color: #465f67; line-height: 1.6; }
.header-btn { flex-shrink: 0; background: #f5fbf9; }
.overview { display: grid; grid-template-columns: repeat(auto-fit,minmax(175px,1fr)); gap: 15px; }
.overview-pair { display: flex; flex-direction: column; gap: 4px; word-break: break-word; }
.login-panel { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(200px, 1fr); gap: 15px; align-items: start; }
@media (max-width: 770px) {
  .workspace { display: block; }
  .rail { position: static; max-height: none; min-height: 0; padding: 12px; }
  .rail-brand { padding-bottom: 9px; }
  .navigation { padding: 7px 0; gap: 4px; }
  .nav-group { display: flex; align-items: center; gap: 4px; width: 100%; overflow: auto; }
  .nav-label { flex: 0 0 auto; white-space: nowrap; padding-left: 4px; }
  .nav-item { flex: 0 0 auto; width: auto; white-space: nowrap; }
  .rail-account { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding-top: 7px; }
  .content { padding: 14px 12px 25px; }
  .page-header { padding: 14px; }
  .page-title { font-size: 21px; }
  .login-panel { grid-template-columns: 1fr; }
}
</style>
