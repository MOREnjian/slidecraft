<script setup lang="ts">
import { ref, watch } from 'vue'

import {
  LAYOUT_LABELS,
  parseOutlineJson,
  type LayoutType,
  type OutlineSlide,
  type PresentationOutline,
} from '../api/tasks'

type EditorMode = 'structured' | 'json'

const props = defineProps<{
  modelValue: PresentationOutline
  editable: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [outline: PresentationOutline]
}>()

const mode = ref<EditorMode>('structured')
const jsonText = ref(JSON.stringify(props.modelValue, null, 2))
const jsonError = ref('')

watch(
  () => props.modelValue,
  (next) => {
    if (mode.value === 'structured') {
      jsonText.value = JSON.stringify(next, null, 2)
    }
  },
  { deep: true },
)

function clone(outline: PresentationOutline): PresentationOutline {
  return {
    ...outline,
    slides: outline.slides.map((slide) => ({
      ...slide,
      key_points: [...slide.key_points],
    })),
  }
}

function commit(outline: PresentationOutline): void {
  emit('update:modelValue', outline)
}

function updateRoot(
  field: 'title' | 'audience' | 'purpose' | 'narrative',
  value: string,
): void {
  commit({ ...props.modelValue, [field]: value })
}

function updateSlide(index: number, patch: Partial<OutlineSlide>): void {
  const next = clone(props.modelValue)
  const current = next.slides[index]
  if (!current) return
  next.slides[index] = { ...current, ...patch }
  commit(next)
}

function inputValue(event: Event): string {
  return (event.target as HTMLInputElement | HTMLTextAreaElement).value
}

function updateLayout(index: number, event: Event): void {
  const value = (event.target as HTMLSelectElement).value as LayoutType
  updateSlide(index, { layout_type: value })
}

function updatePoints(index: number, event: Event): void {
  const textarea = event.target as HTMLTextAreaElement
  // Keep blank lines while typing so Enter behaves normally. Outline validation
  // reports any empty point before confirmation can be submitted.
  updateSlide(index, { key_points: textarea.value.split(/\r?\n/) })
}

function addSlide(): void {
  if (!props.editable) return
  const next = clone(props.modelValue)
  const last = next.slides[next.slides.length - 1]
  next.slides.push({
    slide_index: next.slides.length,
    title: '',
    key_message: '',
    layout_type: last?.layout_type ?? 'BULLET_LIST',
    key_points: [''],
  })
  commit(next)
}

function removeSlide(index: number): void {
  if (!props.editable || props.modelValue.slides.length <= 1) return
  const next = clone(props.modelValue)
  next.slides.splice(index, 1)
  next.slides = next.slides.map((slide, slideIndex) => ({
    ...slide,
    slide_index: slideIndex,
  }))
  commit(next)
}

function switchMode(nextMode: EditorMode): void {
  if (nextMode === mode.value) return
  if (nextMode === 'structured') {
    // Invalid JSON was never applied to the canonical outline, so returning to
    // the form discards only the unparseable draft.
    jsonText.value = JSON.stringify(props.modelValue, null, 2)
    jsonError.value = ''
  } else {
    jsonText.value = JSON.stringify(props.modelValue, null, 2)
  }
  mode.value = nextMode
}

function updateJson(event: Event): void {
  jsonText.value = inputValue(event)
  try {
    const parsed = parseOutlineJson(jsonText.value)
    jsonError.value = ''
    commit(parsed)
  } catch (error) {
    jsonError.value = error instanceof Error ? error.message : 'JSON 格式不正确。'
  }
}
</script>

<template>
  <div class="outline-editor">
    <div v-if="props.editable" class="editor-toolbar">
      <div class="segmented-control" role="tablist" aria-label="大纲编辑方式">
        <button
          type="button"
          role="tab"
          :aria-selected="mode === 'structured'"
          :class="{ active: mode === 'structured' }"
          @click="switchMode('structured')"
        >
          结构化编辑
        </button>
        <button
          type="button"
          role="tab"
          :aria-selected="mode === 'json'"
          :class="{ active: mode === 'json' }"
          @click="switchMode('json')"
        >
          JSON 源码
        </button>
      </div>
      <button
        v-if="mode === 'structured'"
        type="button"
        class="text-action"
        @click="addSlide"
      >
        ＋ 添加一页
      </button>
      <span v-else class="field-hint">修改后会实时校验并同步到结构化表单</span>
    </div>

    <template v-if="mode === 'json' && props.editable">
      <textarea
        class="field json-editor"
        :value="jsonText"
        spellcheck="false"
        aria-label="大纲 JSON 源码"
        @input="updateJson"
      />
      <small v-if="jsonError" class="inline-error" role="alert">{{ jsonError }}</small>
    </template>

    <template v-else>
      <div class="outline-meta-grid">
        <label class="field field-wide">
          <span>演示标题</span>
          <input
            type="text"
            maxlength="200"
            :value="props.modelValue.title"
            :disabled="!props.editable"
            @input="updateRoot('title', inputValue($event))"
          />
        </label>
        <label class="field">
          <span>目标受众</span>
          <input
            type="text"
            maxlength="200"
            :value="props.modelValue.audience"
            :disabled="!props.editable"
            @input="updateRoot('audience', inputValue($event))"
          />
        </label>
        <label class="field">
          <span>演示目的</span>
          <input
            type="text"
            maxlength="500"
            :value="props.modelValue.purpose"
            :disabled="!props.editable"
            @input="updateRoot('purpose', inputValue($event))"
          />
        </label>
        <label class="field field-wide">
          <span>叙事逻辑</span>
          <textarea
            rows="3"
            maxlength="1500"
            :value="props.modelValue.narrative"
            :disabled="!props.editable"
            @input="updateRoot('narrative', inputValue($event))"
          />
        </label>
      </div>

      <ol class="outline-slide-list">
        <li
          v-for="(slide, index) in props.modelValue.slides"
          :key="index"
          class="outline-slide-row"
        >
          <span class="outline-slide-number">{{ String(index + 1).padStart(2, '0') }}</span>
          <div class="outline-slide-fields">
            <div class="outline-slide-topline">
              <label class="field field-grow">
                <span>页面标题</span>
                <input
                  type="text"
                  maxlength="200"
                  :value="slide.title"
                  :disabled="!props.editable"
                  @input="updateSlide(index, { title: inputValue($event) })"
                />
              </label>
              <label class="field layout-field">
                <span>页面布局</span>
                <select
                  :value="slide.layout_type"
                  :disabled="!props.editable"
                  @change="updateLayout(index, $event)"
                >
                  <option
                    v-for="(label, layout) in LAYOUT_LABELS"
                    :key="layout"
                    :value="layout"
                  >
                    {{ label }}
                  </option>
                </select>
              </label>
              <button
                v-if="props.editable"
                type="button"
                class="remove-slide"
                :disabled="props.modelValue.slides.length <= 1"
                :aria-label="`删除第 ${index + 1} 页`"
                @click="removeSlide(index)"
              >
                删除
              </button>
            </div>

            <label class="field">
              <span>核心信息</span>
              <input
                type="text"
                maxlength="500"
                :value="slide.key_message"
                :disabled="!props.editable"
                @input="updateSlide(index, { key_message: inputValue($event) })"
              />
            </label>

            <label class="field">
              <span>支撑要点 <small>每行一条</small></span>
              <textarea
                rows="4"
                :value="slide.key_points.join('\n')"
                :disabled="!props.editable"
                @input="updatePoints(index, $event)"
              />
            </label>
          </div>
        </li>
      </ol>
    </template>
  </div>
</template>
