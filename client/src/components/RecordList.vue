<template>
  <view v-if="!items.length" class="card empty">{{ empty }}</view>
  <view v-else class="records">
    <view v-for="(item, index) in items" :key="item.id ?? index" class="card record">
      <view class="row between">
        <text class="record-title">{{ display(titleKey, item[titleKey] ?? item.id) }}</text>
        <text v-if="statusKey && item[statusKey]" :class="['pill', tone(item[statusKey])]">{{ display(statusKey, item[statusKey]) }}</text>
      </view>
      <view v-if="fields.length" class="details">
        <view v-for="key in fields" :key="key" class="pair">
          <text class="caption">{{ labels[key] || key }}</text>
          <text class="value">{{ display(key, item[key]) }}</text>
        </view>
      </view>
      <button v-if="clickable" class="btn more" @click="$emit('select', item)">{{ action }}</button>
    </view>
  </view>
</template>

<script setup>
import { display, labels } from '../model'
defineProps({
  items: { type: Array, default: () => [] }, fields: { type: Array, default: () => [] },
  titleKey: { type: String, default: 'title' }, statusKey: String,
  clickable: { type: Boolean, default: true }, action: { type: String, default: '查看详情' },
  empty: { type: String, default: '暂无符合条件的记录' },
})
defineEmits(['select'])
function tone(status) {
  if (['revoked','failed','fault','disabled','returned','rejected','exception'].includes(status)) return 'error'
  if (['paid','accepted','approved','paid','normal','refunded','done'].includes(status)) return 'success'
  if (['appealing','pending','supplement','unprocessed','maintenance'].includes(status)) return 'warning'
  return ''
}
</script>

<style scoped>
.records { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 13px; align-items: stretch; }
.record { display: flex; flex-direction: column; gap: 12px; }
.record-title { display: block; font-size: 16px; font-weight: 750; word-break: break-word; }
.details { display: grid; gap: 5px; }
.pair { display: grid; grid-template-columns: minmax(68px, 0.38fr) minmax(0, 1fr); gap: 7px; }
.value { word-break: break-word; line-height: 1.55; }
.more { align-self: flex-start; margin-top: auto; }
@media (max-width: 450px) { .records { grid-template-columns: 1fr; } }
</style>
