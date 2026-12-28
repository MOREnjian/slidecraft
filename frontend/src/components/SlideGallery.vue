<script setup lang="ts">
import { LAYOUT_LABELS, type Slide } from '../api/tasks'

defineProps<{
  slides: Slide[]
}>()

const layoutMarks: Record<string, string> = {
  TITLE: 'T',
  BULLET_LIST: 'B',
  TWO_COLUMN: '2',
  IMAGE_TEXT: 'I',
  CHART: 'C',
}

function textValue(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

function textList(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return []
  }
  return value.filter((item): item is string => typeof item === 'string' && Boolean(item.trim()))
}

function numberList(value: unknown): number[] {
  if (!Array.isArray(value)) {
    return []
  }
  return value
    .map((item) => (typeof item === 'number' ? item : Number(item)))
    .filter((item) => Number.isFinite(item))
}

interface ChartSeriesView {
  name: string
  values: number[]
}

function chartSeries(slide: Slide): ChartSeriesView[] {
  const raw = slide.content.chart_series
  if (!Array.isArray(raw)) {
    return []
  }
  return raw
    .map((item) => {
      if (typeof item !== 'object' || item === null) {
        return null
      }
      const record = item as Record<string, unknown>
      return {
        name: textValue(record.name) || '系列',
        values: numberList(record.values),
      }
    })
    .filter((item): item is ChartSeriesView => item !== null)
}

function chartMax(slide: Slide): number {
  const values = chartSeries(slide).flatMap((series) => series.values.map((value) => Math.abs(value)))
  return Math.max(1, ...values)
}

function barHeight(value: number, maximum: number): string {
  if (value === 0) {
    return '4%'
  }
  return `${Math.max(12, Math.round((Math.abs(value) / maximum) * 100))}%`
}

function layoutLabel(layout: string): string {
  return LAYOUT_LABELS[layout as keyof typeof LAYOUT_LABELS] ?? layout
}
</script>

<template>
  <div class="slide-grid">
    <article v-for="slide in slides" :key="slide.id" class="slide-card">
      <header class="slide-card-header">
        <div class="slide-card-id">
          <span class="layout-mark">{{ layoutMarks[slide.layout_type] ?? 'S' }}</span>
          <div>
            <strong>第 {{ slide.slide_index + 1 }} 页</strong>
            <span>{{ layoutLabel(slide.layout_type) }}</span>
          </div>
        </div>
        <span
          class="validation-pill"
          :class="slide.validation_status.toLowerCase()"
        >
          {{ slide.validation_status === 'PASSED' ? '校验通过' : slide.validation_status === 'FAILED' ? '校验失败' : '待校验' }}
        </span>
      </header>

      <div class="slide-canvas" :class="`canvas-${slide.layout_type.toLowerCase()}`">
        <template v-if="slide.layout_type === 'TITLE'">
          <span class="canvas-kicker">SLIDECRAFT PRESENTATION</span>
          <h3>{{ slide.title }}</h3>
          <p class="title-subtitle">{{ textValue(slide.content.subtitle) || slide.title }}</p>
        </template>

        <template v-else-if="slide.layout_type === 'BULLET_LIST'">
          <h3>{{ slide.title }}</h3>
          <ul class="bullet-preview">
            <li v-for="point in textList(slide.content.bullets)" :key="point">{{ point }}</li>
          </ul>
        </template>

        <template v-else-if="slide.layout_type === 'TWO_COLUMN'">
          <h3>{{ slide.title }}</h3>
          <div class="column-preview">
            <div>
              <span>左栏</span>
              <ul>
                <li v-for="point in textList(slide.content.left_column)" :key="point">{{ point }}</li>
              </ul>
            </div>
            <div>
              <span>右栏</span>
              <ul>
                <li v-for="point in textList(slide.content.right_column)" :key="point">{{ point }}</li>
              </ul>
            </div>
          </div>
        </template>

        <template v-else-if="slide.layout_type === 'IMAGE_TEXT'">
          <h3>{{ slide.title }}</h3>
          <div class="image-text-preview">
            <div class="image-placeholder">
              <span>图像占位</span>
              <p>{{ textValue(slide.content.image_placeholder_description) || '此处将放置主题配图' }}</p>
            </div>
            <ul class="bullet-preview">
              <li v-for="point in textList(slide.content.bullets)" :key="point">{{ point }}</li>
            </ul>
          </div>
        </template>

        <template v-else>
          <h3>{{ slide.title }}</h3>
          <p class="chart-heading">{{ textValue(slide.content.chart_title) || '数据概览' }}</p>
          <div class="chart-preview" role="img" aria-label="结构化数据图表预览">
            <div
              v-for="(category, categoryIndex) in textList(slide.content.chart_categories)"
              :key="`${category}-${categoryIndex}`"
              class="chart-group"
            >
              <div class="chart-bars">
                <div
                  v-for="(series, seriesIndex) in chartSeries(slide)"
                  :key="`${series.name}-${seriesIndex}`"
                  class="chart-bar"
                  :class="`series-${seriesIndex % 3}`"
                  :style="{ height: barHeight(series.values[categoryIndex] ?? 0, chartMax(slide)) }"
                  :title="`${series.name}: ${series.values[categoryIndex] ?? 0}`"
                />
              </div>
              <span>{{ category }}</span>
            </div>
          </div>
        </template>
      </div>

      <div v-if="textValue(slide.content.speaker_notes)" class="speaker-notes">
        <span>演讲备注</span>
        <p>{{ textValue(slide.content.speaker_notes) }}</p>
      </div>
      <ul v-if="slide.validation_messages.length" class="validation-messages">
        <li v-for="message in slide.validation_messages" :key="message">{{ message }}</li>
      </ul>
    </article>
  </div>
</template>
