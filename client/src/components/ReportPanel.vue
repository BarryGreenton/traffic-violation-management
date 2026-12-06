<template>
  <view v-if="data" class="stack">
    <view class="metric-grid">
      <view class="card metric"><text class="caption">有效违章</text><text>{{ data.total }}</text></view>
      <view class="card metric"><text class="caption">罚款收入</text><text>¥{{ data.finance.principal }}</text></view>
      <view class="card metric"><text class="caption">滞纳金收入</text><text>¥{{ data.finance.late_fees }}</text></view>
      <view class="card metric"><text class="caption">退款金额</text><text>¥{{ data.finance.refunded }}</text></view>
    </view>
    <view class="card stack">
      <text class="heading">违章趋势</text>
      <text v-if="!data.trend.length" class="caption">此范围暂无违章数据</text>
      <view v-for="point in data.trend.slice(-24)" :key="point.period" class="bar-row">
        <text class="caption">{{ point.period }}</text>
        <view class="bar-track"><view class="bar" :style="{ width: 100 * point.cases / maxCount + '%' }" /></view>
        <text>{{ point.cases }}</text>
      </view>
    </view>
    <view class="card stack">
      <text class="heading">区域违章热度</text>
      <view v-if="markers.length" class="heat">
        <view v-for="marker in markers" :key="marker.road + marker.region" class="marker"
          :aria-label="marker.road" :style="marker.style" @click="$emit('location', marker)">{{ marker.cases }}</view>
      </view>
      <text class="caption">按路段经纬度相对位置绘制。点击热度标记可打开定位。</text>
    </view>
    <view v-for="section in sections" :key="section.key" class="stack">
      <text class="heading">{{ section.title }}</text>
      <RecordList :items="data[section.key]" :title-key="section.heading" :fields="section.fields" :clickable="false" />
    </view>
  </view>
</template>

<script setup>
import { computed } from 'vue'
import RecordList from './RecordList.vue'

const props = defineProps({ data: Object })
defineEmits(['location'])
const maxCount = computed(() => Math.max(1, ...props.data.trend.map((point) => point.cases)))
const markers = computed(() => {
  const points = props.data.heat.filter((p) => p.longitude != null && p.latitude != null)
  if (!points.length) return []
  const minX = Math.min(...points.map((p) => Number(p.longitude))), maxX = Math.max(...points.map((p) => Number(p.longitude)))
  const minY = Math.min(...points.map((p) => Number(p.latitude))), maxY = Math.max(...points.map((p) => Number(p.latitude)))
  const max = Math.max(...points.map((p) => p.cases))
  function scaled(current, low, high) { return low === high ? 50 : 12 + 76 * (current - low) / (high - low) }
  return points.map((p) => ({ ...p, style: {
    left: scaled(Number(p.longitude), minX, maxX) + '%', top: (100 - scaled(Number(p.latitude), minY, maxY)) + '%',
    opacity: 0.6 + 0.4 * p.cases / max, width: 24 + 19 * p.cases / max + 'px', height: 24 + 19 * p.cases / max + 'px',
  } }))
})
const sections = [
  { key:'types',title:'类型分布',heading:'name',fields:['code','cases','percent'] },
  { key:'heat',title:'路段热度明细',heading:'road',fields:['region','cases','longitude','latitude'] },
  { key:'vehicles',title:'车辆违章排行',heading:'plate_no',fields:['plate_color','cases','unprocessed'] },
  { key:'repeat_unprocessed',title:'多次未处理车辆',heading:'plate_no',fields:['plate_color','cases'] },
  { key:'enforcement',title:'执法效能',heading:'brigade',fields:['entered','approved','approval_rate','appeal_rate','success_rate'] },
  { key:'learning',title:'学习教育',heading:'kind',fields:['learners','enrolments','completion_rate','pass_rate'] },
]
</script>

<style scoped>
.metric-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:12px; }
.metric { display:flex; flex-direction:column; gap:5px; font-size:25px; font-weight:700; }
.bar-row { display:grid; grid-template-columns:80px minmax(80px,1fr) 30px; gap:10px; align-items:center; }
.bar-track { height:12px; border-radius:4px; background:#e3eeee; overflow:hidden; }
.bar { height:100%; background:#428d87; }
.heat { height:180px; border:1px solid #d8e7e7; border-radius:8px; position:relative; background:repeating-linear-gradient(0deg,#f4f8f8,#f4f8f8 26px,#e3eeee 27px,#f4f8f8 28px); }
.marker { position:absolute; transform:translate(-50%,-50%); border-radius:50%; background:#b45a27; color:#fff; display:flex; justify-content:center; align-items:center; font-weight:700; }
</style>
