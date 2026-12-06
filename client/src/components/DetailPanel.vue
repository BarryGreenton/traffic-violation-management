<template>
  <view v-if="item" class="card stack panel">
    <view class="row between">
      <text class="heading">{{ title }}</text>
      <button class="btn" @click="$emit('close')">关闭详情</button>
    </view>
    <view v-if="fields.length" class="pairs">
      <view v-for="key in fields" :key="key" class="data">
        <text class="caption">{{ labels[key] || key }}</text>
        <text>{{ display(key, item[key]) }}</text>
      </view>
    </view>
    <view v-if="files.length" class="stack">
      <text class="heading">证据附件</text>
      <view v-for="file in files" :key="file.id" class="row between">
        <text>{{ file.original_name }}</text>
        <button class="btn" @click="$emit('file', file)">打开</button>
      </view>
    </view>
    <view v-for="group in groups.filter((group) => group.rows?.length)" :key="group.label" class="stack">
      <text class="heading">{{ group.label }}</text>
      <view v-for="(row,index) in group.rows" :key="row.id || index" class="nested">
        <view v-for="key in group.fields" :key="key" class="data">
          <text class="caption">{{ labels[key] || key }}</text>
          <text>{{ display(key, row[key]) }}</text>
        </view>
      </view>
    </view>
    <view v-if="actions.length" class="row">
      <button v-for="option in actions" :key="option.label" :class="['btn', option.primary ? 'primary' : '']" @click="option.run()">
        {{ option.label }}
      </button>
    </view>
  </view>
</template>

<script setup>
import { display, labels } from '../model'
defineProps({
  item: Object, title: String, fields: { type: Array, default: () => [] }, files: { type: Array, default: () => [] },
  actions: { type: Array, default: () => [] }, groups: { type: Array, default: () => [] },
})
defineEmits(['close','file'])
</script>

<style scoped>
.panel { border-top: 3px solid #327978; }
.pairs, .nested { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px 16px; }
.nested { background: #f0f6f6; padding: 11px; border-radius: 8px; }
.data { display: flex; flex-direction: column; gap: 4px; overflow-wrap: anywhere; line-height: 1.5; min-width: 0; }
@media (max-width: 420px) { .pairs, .nested { grid-template-columns: repeat(2,minmax(0,1fr)); } }
</style>
