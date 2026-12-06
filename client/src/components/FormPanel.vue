<template>
  <view class="card stack">
    <view v-if="title" class="row between">
      <text class="heading">{{ title }}</text>
      <button v-if="closable" class="btn" @click="$emit('close')">关闭</button>
    </view>
    <view class="form-grid">
      <view v-for="item in fields" :key="item.key" :class="['field-wrap', { wide: ['textarea','json','files'].includes(item.type) }]">
        <text class="label">{{ item.label }}<text v-if="item.required" class="required"> *</text></text>
        <picker v-if="item.type === 'select'" :range="item.options" range-key="label" :value="selectIndex(item)" @change="select(item, $event)">
          <view class="field picker">{{ selected(item) }} <text class="muted">⌄</text></view>
        </picker>
        <view v-else-if="item.type === 'boolean'" class="row toggle">
          <switch :checked="Boolean(values[item.key])" color="#126766" @change="values[item.key] = $event.detail.value" />
        </view>
        <picker v-else-if="item.type === 'date'" mode="date" :value="values[item.key] || ''" @change="values[item.key] = $event.detail.value">
          <view class="field picker">{{ values[item.key] || '选择日期' }} <text class="muted">⌄</text></view>
        </picker>
        <view v-else-if="item.type === 'files'" class="stack">
          <view class="row">
            <button type="default" class="btn" :disabled="busy" @click="pick('image')">拍照或选图片</button>
            <button type="default" class="btn" :disabled="busy" @click="pick('video')">选 MP4 视频</button>
            <!-- #ifndef APP-PLUS -->
            <button type="default" class="btn" :disabled="busy" @click="pick('file')">选择文件</button>
            <!-- #endif -->
          </view>
          <view v-for="file in attachments" :key="file.id" class="row between caption">
            <text>{{ file.original_name }} · #{{ file.id }}</text>
            <button class="btn" @click="remove(file.id)">移除</button>
          </view>
        </view>
        <textarea v-else-if="['textarea','json'].includes(item.type)" :value="values[item.key] ?? ''"
          :placeholder="item.hint || ''" :maxlength="-1" class="field" @input="values[item.key] = $event.detail.value" />
        <input v-else :value="values[item.key] ?? ''" :password="item.type === 'password'"
          :placeholder="item.hint || ''" :maxlength="item.type === 'datetime' ? 19 : 350"
          class="field" @input="values[item.key] = $event.detail.value" />
        <text v-if="item.help" class="caption">{{ item.help }}</text>
      </view>
    </view>
    <view v-if="location" class="row">
      <button class="btn" @click="showMap = !showMap">地图选点</button>
      <button class="btn" @click="locate">获取当前位置</button>
    </view>
    <view v-if="location && showMap" class="stack">
      <view class="row between">
        <text class="caption">离线教学地图。选择示例路口，自动填写道路和经纬度。</text>
        <button class="btn" @click="chooseLocation">调用端侧地图</button>
      </view>
      <view class="demo-map">
        <view class="north-road" /><view class="east-road" /><view class="connecting-road" />
        <button v-for="point in demoMap" :key="point.name" class="btn pin" :style="point.pin" @click="selectDemo(point)">{{ point.name }}</button>
      </view>
    </view>
    <text v-if="error" class="notice error">{{ error }}</text>
    <view class="row">
      <button class="btn primary" :disabled="busy || submitting" @click="submit">{{ busy ? '附件上传中' : submitting ? '正在提交' : submitLabel }}</button>
      <button v-if="clearable" class="btn" @click="clear">清除</button>
    </view>
  </view>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import { upload } from '../api'

const props = defineProps({
  fields: { type: Array, default: () => [] }, initial: { type: Object, default: () => ({}) },
  title: String, submitLabel: { type: String, default: '提交' }, closable: Boolean, location: Boolean,
  submitting: Boolean, clearable: Boolean,
})
const emit = defineEmits(['submit', 'close', 'clear'])
const values = reactive({})
const attachments = ref([])
const busy = ref(false)
const error = ref('')
const showMap = ref(false)
const demoMap = [
  { name:'教学路口', road:'示范大道', longitude:113.325, latitude:23.150, pin:{left:'61%',top:'62%'} },
  { name:'教学北门', road:'校园北路', longitude:113.323, latitude:23.151, pin:{left:'30%',top:'28%'} },
]

function initialize() {
  for (const key of Object.keys(values)) delete values[key]
  for (const item of props.fields) {
    let value = props.initial[item.key] ?? item.initial
    if (item.type === 'json' && value != null && typeof value === 'object') value = JSON.stringify(value, null, 2)
    if (item.type === 'boolean') value = Boolean(value)
    if (item.type === 'datetime' && value) value = String(value).replace('T', ' ').slice(0, 19)
    values[item.key] = value ?? ''
  }
  attachments.value = (props.initial.evidence || []).slice()
  error.value = ''
}
watch(() => [props.fields, props.initial], initialize, { immediate: true })

function selectIndex(item) {
  return Math.max(0, item.options.findIndex(({ value }) => value === values[item.key]))
}
function selected(item) {
  return item.options.find(({ value }) => value === values[item.key])?.label || '请选择'
}
function select(item, event) {
  values[item.key] = item.options[Number(event.detail.value)]?.value ?? ''
}
function clear() {
  initialize()
  emit('clear')
}
function remove(id) {
  attachments.value = attachments.value.filter((file) => file.id !== id)
}
function pick(kind) {
  error.value = ''
  const fail = (result) => { if (!result.errMsg?.includes('cancel')) error.value = '无法选择文件，请检查端侧权限' }
  async function saved(paths) {
    busy.value = true
    try {
      for (const path of paths) {
        if (attachments.value.length >= 12) throw new Error('每张表单最多可添加 12 个附件')
        attachments.value.push(await upload(path))
      }
    } catch (problem) { error.value = problem.message }
    finally { busy.value = false }
  }
  if (kind === 'image') uni.chooseImage({ count: 4, success: (result) => saved(result.tempFilePaths), fail })
  if (kind === 'video') uni.chooseVideo({ sourceType: ['album', 'camera'], success: (result) => saved([result.tempFilePath]), fail })
  if (kind === 'file') {
    // #ifdef H5
    uni.chooseFile({ count: 3, success: (result) => saved(result.tempFiles.map((file) => file.path)), fail })
    // #endif
    // #ifdef MP-WEIXIN
    wx.chooseMessageFile({ count: 3, type: 'file', success: (result) => saved(result.tempFiles.map((file) => file.path)), fail })
    // #endif
  }
}
function setLocation(result) {
  values.longitude = Number(result.longitude).toFixed(7)
  values.latitude = Number(result.latitude).toFixed(7)
}
function selectDemo(point) {
  setLocation(point)
  values.road = point.road
  values.road_position = point.name
  showMap.value = false
}
function chooseLocation() {
  uni.chooseLocation({
    success: (result) => { setLocation(result); if (result.name) values.road_position = result.name },
    fail: () => { error.value = '地图选点不可用，可以直接填写经纬度和道路位置' },
  })
}
function locate() {
  uni.getLocation({ type: 'gcj02', success: setLocation, fail: () => { error.value = '未能获取定位，请手动填写' } })
}
function submit() {
  error.value = ''
  const fields = {}
  for (const item of props.fields) {
    let value = item.type === 'files' ? attachments.value.map(({ id }) => id) : values[item.key]
    if (typeof value === 'string') value = value.trim()
    if (item.required && (value === '' || value == null || (Array.isArray(value) && !value.length))) {
      error.value = '请填写' + item.label
      return
    }
    if (value === '' || value == null) {
      if (item.nullable) fields[item.key] = null
      continue
    }
    if (item.type === 'number') {
      value = Number(value)
      if (!Number.isFinite(value)) { error.value = item.label + '需要填写数字'; return }
    }
    if (item.type === 'json') {
      try { value = typeof value === 'string' ? JSON.parse(value) : value }
      catch { error.value = item.label + '不是有效的 JSON'; return }
    }
    if (item.type === 'datetime') value = value.replace(' ', 'T')
    fields[item.key] = value
  }
  emit('submit', fields)
}
</script>

<style scoped>
.form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(205px, 1fr)); gap: 14px 16px; }
.field-wrap { min-width: 0; display: flex; flex-direction: column; gap: 5px; }
.field-wrap.wide { grid-column: 1 / -1; }
.label { font-size: 12px; font-weight: 700; }
.required { color: #a63a34; }
.picker { display: flex; justify-content: space-between; align-items: center; }
.toggle { min-height: 42px; }
.demo-map { height: 170px; position: relative; background: #e9f2e8; border: 1px solid #d3e4df; border-radius: 8px; overflow: hidden; }
.north-road, .east-road, .connecting-road { position: absolute; border: 2px solid #d3e0dc; background: white; }
.north-road { left: 0; width: 90%; top: 24%; height: 14px; transform: rotate(-3deg); }
.east-road { left: 10%; width: 90%; top: 59%; height: 17px; transform: rotate(5deg); }
.connecting-road { left: 46%; top: 0; width: 15px; height: 100%; transform: rotate(29deg); }
.pin { position: absolute; z-index: 1; transform: translate(-50%, -50%); background: #126766; color: white; }
@media (max-width: 480px) { .form-grid { grid-template-columns: 1fr; } }
</style>
