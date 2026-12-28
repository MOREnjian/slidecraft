<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, Download, Plus, Refresh } from '@element-plus/icons-vue'

import OutlineEditor from '../components/OutlineEditor.vue'
import SlideGallery from '../components/SlideGallery.vue'
import {
  confirmTaskOutline, createTask, formatDateTime, getErrorMessage, getPresentation,
  getPresentationSlides, getTask, isRunningStatus, listTasks, taskTitle, validateOutline,
  type Artifact, type Presentation, type PresentationOutline, type PresentationRequest,
  type Slide, type Task, type TaskStatus,
} from '../api/tasks'

const props = defineProps<{ taskId?: string }>()
const router = useRouter()
const tasks = ref<Task[]>([])
const tasksLoading = ref(false)
const tasksError = ref('')
const creating = ref(false)
const createError = ref('')
const form = reactive<PresentationRequest>({
  topic: '', audience: '', purpose: '', slide_count: 8, style: '简洁商务',
})
const formErrors = reactive<Record<keyof PresentationRequest, string>>({
  topic: '', audience: '', purpose: '', slide_count: '', style: '',
})
const selectedTask = ref<Task | null>(null)
const detailLoading = ref(false)
const detailError = ref('')
const outlineDraft = ref<PresentationOutline | null>(null)
const outlineDirty = ref(false)
const outlineTaskId = ref('')
const outlineConfirmed = ref(false)
const confirming = ref(false)
const confirmError = ref('')
const presentation = ref<Presentation | null>(null)
const slides = ref<Slide[]>([])
const presentationLoading = ref(false)
const presentationError = ref('')
const loadedPresentationId = ref('')
let pollTimer: ReturnType<typeof setTimeout> | undefined
let detailRequest = 0
let presentationRequest = 0

const STATUS_META: Record<TaskStatus, { label: string; description: string }> = {
  QUEUED: { label: '排队中', description: '任务已创建，正在等待分析。' },
  ANALYZING: { label: '分析需求', description: '正在理解主题、受众与演示目标。' },
  AWAITING_OUTLINE_CONFIRMATION: { label: '等待确认大纲', description: '请检查并修改大纲，确认后开始生成页面。' },
  GENERATING: { label: '生成页面', description: '正在规划每一页的结构化内容。' },
  VALIDATING: { label: '校验内容', description: '正在检查页面完整性和布局约束。' },
  EXPORTING: { label: '导出文稿', description: '正在渲染可编辑 PowerPoint 文件。' },
  COMPLETED: { label: '已完成', description: '演示文稿与产物已就绪。' },
  FAILED: { label: '生成失败', description: '任务未能完成，请查看错误信息后重试。' },
  INTERRUPTED: { label: '已中断', description: '服务重启或执行被中断，请重新创建任务。' },
}
const STATUS_ORDER: TaskStatus[] = [
  'QUEUED', 'ANALYZING', 'AWAITING_OUTLINE_CONFIRMATION', 'GENERATING',
  'VALIDATING', 'EXPORTING', 'COMPLETED',
]

const activeTask = computed(() => selectedTask.value)
const outlineEditable = computed(() => selectedTask.value?.status === 'AWAITING_OUTLINE_CONFIRMATION')
const outlineErrors = computed(() => outlineDraft.value ? validateOutline(outlineDraft.value) : [])
const progressPercent = computed(() => {
  const status = activeTask.value?.status
  const positions: Record<TaskStatus, number> = {
    QUEUED: 10, ANALYZING: 24, AWAITING_OUTLINE_CONFIRMATION: 42, GENERATING: 64,
    VALIDATING: 80, EXPORTING: 92, COMPLETED: 100, FAILED: 100, INTERRUPTED: 100,
  }
  return status ? positions[status] : 0
})
const progressSteps = computed(() => {
  const status = activeTask.value?.status
  if (!status || status === 'FAILED' || status === 'INTERRUPTED') return []
  const currentIndex = STATUS_ORDER.indexOf(status)
  return STATUS_ORDER.map((step, index) => ({
    status: step,
    label: STATUS_META[step].label,
    state: index < currentIndex ? 'done' : index === currentIndex ? 'active' : 'pending',
  }))
})
const currentArtifact = computed<Artifact | undefined>(
  () => activeTask.value?.artifact ?? presentation.value?.artifact ?? presentation.value?.artifacts?.[0],
)
const showPresentation = computed(
  () => presentationLoading.value || Boolean(presentationError.value) ||
    Boolean(presentation.value) || Boolean(slides.value.length) ||
    activeTask.value?.status === 'COMPLETED',
)

function clearPolling(): void {
  if (pollTimer !== undefined) {
    clearTimeout(pollTimer)
    pollTimer = undefined
  }
}

function schedulePoll(taskId: string): void {
  clearPolling()
  pollTimer = setTimeout(() => {
    if (props.taskId === taskId) void loadTask(taskId)
  }, 2000)
}

function statusLabel(status: TaskStatus): string {
  return STATUS_META[status].label
}

function upsertTask(task: Task): void {
  const index = tasks.value.findIndex((item) => item.id === task.id)
  if (index >= 0) tasks.value.splice(index, 1, task)
  else if (task.id) tasks.value.unshift(task)
}

function resetDetail(): void {
  clearPolling()
  detailRequest += 1
  presentationRequest += 1
  selectedTask.value = null
  detailError.value = ''
  outlineDraft.value = null
  outlineDirty.value = false
  outlineTaskId.value = ''
  outlineConfirmed.value = false
  confirmError.value = ''
  presentation.value = null
  slides.value = []
  presentationError.value = ''
  loadedPresentationId.value = ''
}

function applyTask(task: Task): void {
  selectedTask.value = task
  upsertTask(task)
  if (task.outline && (!outlineDirty.value || outlineTaskId.value !== task.id)) {
    outlineDraft.value = task.outline
    outlineTaskId.value = task.id
    outlineDirty.value = false
  }
  if (task.artifact) outlineConfirmed.value = true
  if (task.status === 'COMPLETED' && task.presentation_id) {
    void loadPresentation(task.presentation_id)
  } else if (task.presentation?.slides?.length && task.status === 'COMPLETED') {
    presentation.value = task.presentation
    slides.value = task.presentation.slides
  }
  if (isRunningStatus(task.status)) schedulePoll(task.id)
  else clearPolling()
}

async function loadTask(taskId: string, showSkeleton = false): Promise<void> {
  if (!taskId) return
  clearPolling()
  const requestId = ++detailRequest
  if (showSkeleton) detailLoading.value = true
  detailError.value = ''
  try {
    const task = await getTask(taskId)
    if (requestId !== detailRequest) return
    applyTask(task)
  } catch (error) {
    if (requestId === detailRequest) {
      detailError.value = getErrorMessage(error, '任务详情加载失败，请稍后重试。')
    }
  } finally {
    if (requestId === detailRequest) detailLoading.value = false
  }
}

async function loadPresentation(presentationId: string): Promise<void> {
  if (loadedPresentationId.value === presentationId && slides.value.length) return
  const requestId = ++presentationRequest
  presentationLoading.value = true
  presentationError.value = ''
  try {
    const metadata = await getPresentation(presentationId)
    if (requestId !== presentationRequest) return
    presentation.value = metadata
    let slideList: Slide[] = metadata.slides ?? []
    try {
      const fetched = await getPresentationSlides(presentationId)
      if (fetched.length) slideList = fetched
    } catch (error) {
      if (!slideList.length) throw error
    }
    if (requestId === presentationRequest) {
      slides.value = slideList
      loadedPresentationId.value = presentationId
    }
  } catch (error) {
    if (requestId === presentationRequest) {
      presentationError.value = getErrorMessage(error, '演示文稿内容加载失败。')
    }
  } finally {
    if (requestId === presentationRequest) presentationLoading.value = false
  }
}

async function selectTask(taskId?: string): Promise<void> {
  resetDetail()
  if (!taskId) {
    detailLoading.value = false
    return
  }
  await loadTask(taskId, true)
}

async function loadTasks(): Promise<void> {
  tasksLoading.value = true
  tasksError.value = ''
  try {
    tasks.value = await listTasks()
  } catch (error) {
    tasksError.value = getErrorMessage(error, '任务列表加载失败，请稍后重试。')
  } finally {
    tasksLoading.value = false
  }
}

function validateForm(): boolean {
  formErrors.topic = !form.topic.trim() ? '请输入演示主题。'
    : form.topic.trim().length > 200 ? '主题不能超过 200 个字符。' : ''
  formErrors.audience = !form.audience.trim() ? '请输入目标受众。'
    : form.audience.trim().length > 200 ? '受众不能超过 200 个字符。' : ''
  formErrors.purpose = !form.purpose.trim() ? '请输入演示目的。'
    : form.purpose.trim().length > 500 ? '目的不能超过 500 个字符。' : ''
  formErrors.slide_count = !Number.isInteger(form.slide_count) || form.slide_count < 1 || form.slide_count > 50
    ? '页数必须是 1 到 50 之间的整数。' : ''
  formErrors.style = !form.style.trim() ? '请输入视觉风格。'
    : form.style.trim().length > 100 ? '风格不能超过 100 个字符。' : ''
  return !Object.values(formErrors).some(Boolean)
}

async function submitTask(): Promise<void> {
  if (!validateForm()) return
  creating.value = true
  createError.value = ''
  try {
    const task = await createTask({
      topic: form.topic.trim(), audience: form.audience.trim(), purpose: form.purpose.trim(),
      slide_count: form.slide_count, style: form.style.trim(),
    })
    if (!task.id) throw new Error('创建接口未返回任务 ID。')
    upsertTask(task)
    form.topic = ''
    form.audience = ''
    form.purpose = ''
    await router.push({ name: 'task', params: { taskId: task.id } })
  } catch (error) {
    createError.value = getErrorMessage(error, '创建任务失败，请稍后重试。')
  } finally {
    creating.value = false
  }
}

function updateOutline(outline: PresentationOutline): void {
  outlineDraft.value = outline
  outlineDirty.value = true
  confirmError.value = ''
}

async function confirmOutline(): Promise<void> {
  const task = activeTask.value
  const outline = outlineDraft.value
  if (!task || !outline || outlineErrors.value.length) {
    confirmError.value = '请先修正大纲校验问题。'
    return
  }
  confirming.value = true
  confirmError.value = ''
  try {
    const returnedTask = await confirmTaskOutline(task.id, outline)
    outlineDirty.value = false
    outlineConfirmed.value = true
    if (returnedTask) applyTask(returnedTask)
    await loadTask(task.id)
  } catch (error) {
    confirmError.value = getErrorMessage(error, '确认大纲失败，请稍后重试。')
  } finally {
    confirming.value = false
  }
}

function openTask(taskId: string): void { void router.push({ name: 'task', params: { taskId } }) }
function goHome(): void { void router.push({ name: 'home' }) }
function refreshCurrent(): void {
  if (props.taskId) void loadTask(props.taskId, true)
  else void loadTasks()
}

watch(() => props.taskId, (taskId) => { void selectTask(taskId) }, { immediate: true })
onMounted(() => { void loadTasks() })
onBeforeUnmount(() => {
  clearPolling()
  detailRequest += 1
  presentationRequest += 1
})
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <button type="button" class="brand" aria-label="返回 SlideCraft 首页" @click="goHome">
        <span class="brand-mark">S</span>
        <span><strong>SlideCraft</strong><small>结构化演示工作台</small></span>
      </button>
      <div class="topbar-actions">
        <span class="service-indicator"><i /> API · /api/v1</span>
        <el-button :icon="Refresh" :loading="tasksLoading" round @click="loadTasks">刷新任务</el-button>
      </div>
    </header>

    <main v-if="!taskId" class="workspace home-workspace">
      <section class="hero">
        <div>
          <p class="eyebrow">IDEA → OUTLINE → EDITABLE DECK</p>
          <h1>把一次演示，整理成一条清晰的故事线。</h1>
        </div>
        <p class="lead">
          填写受众与目标，生成可人工修订的结构化大纲。确认后，SlideCraft
          会规划页面内容、校验布局并交付可编辑的 PowerPoint。
        </p>
        <div class="hero-notes" aria-label="工作流说明">
          <span><b>01</b> 描述演示需求</span>
          <span><b>02</b> 审阅并确认大纲</span>
          <span><b>03</b> 查看页面与下载 PPTX</span>
        </div>
      </section>

      <div class="dashboard-grid">
        <section class="surface create-panel">
          <div class="section-heading">
            <div><p class="section-index">NEW DECK</p><h2>创建生成任务</h2></div>
            <span class="step-badge">约 1 分钟</span>
          </div>
          <el-alert v-if="createError" :title="createError" type="error" :closable="false" show-icon class="panel-alert" />
          <form class="create-form" novalidate @submit.prevent="submitTask">
            <label class="field">
              <span>演示主题 <em>*</em></span>
              <input v-model="form.topic" type="text" maxlength="200" placeholder="例如：2027 年绿色门店增长计划" :aria-invalid="Boolean(formErrors.topic)" />
              <small v-if="formErrors.topic" class="inline-error">{{ formErrors.topic }}</small>
            </label>
            <div class="field-pair">
              <label class="field">
                <span>目标受众 <em>*</em></span>
                <input v-model="form.audience" type="text" maxlength="200" placeholder="例如：区域运营负责人" :aria-invalid="Boolean(formErrors.audience)" />
                <small v-if="formErrors.audience" class="inline-error">{{ formErrors.audience }}</small>
              </label>
              <label class="field">
                <span>视觉风格 <em>*</em></span>
                <input v-model="form.style" type="text" maxlength="100" list="style-options" placeholder="简洁商务" :aria-invalid="Boolean(formErrors.style)" />
                <datalist id="style-options">
                  <option value="简洁商务" /><option value="温暖叙事" />
                  <option value="科技理性" /><option value="创意活力" />
                </datalist>
                <small v-if="formErrors.style" class="inline-error">{{ formErrors.style }}</small>
              </label>
            </div>
            <label class="field">
              <span>演示目的 <em>*</em></span>
              <textarea v-model="form.purpose" rows="3" maxlength="500" placeholder="希望听众听完后理解什么、相信什么或采取什么行动？" :aria-invalid="Boolean(formErrors.purpose)" />
              <small v-if="formErrors.purpose" class="inline-error">{{ formErrors.purpose }}</small>
            </label>
            <div class="field">
              <span>期望页数 <em>*</em></span>
              <div class="count-control">
                <input v-model.number="form.slide_count" type="number" min="1" max="50" aria-label="期望页数" />
                <div class="count-presets" aria-label="常用页数">
                  <button v-for="count in [6, 8, 10, 12]" :key="count" type="button" :class="{ active: form.slide_count === count }" @click="form.slide_count = count">{{ count }} 页</button>
                </div>
              </div>
              <small v-if="formErrors.slide_count" class="inline-error">{{ formErrors.slide_count }}</small>
            </div>
            <button type="submit" class="primary-action" :disabled="creating">
              <el-icon><Plus /></el-icon>{{ creating ? '正在创建任务…' : '生成结构大纲' }}
            </button>
            <p class="form-footnote">创建后先返回大纲供你确认，不会直接生成最终文件。</p>
          </form>
        </section>

        <section class="surface task-list-panel">
          <div class="section-heading">
            <div><p class="section-index">TASK ARCHIVE</p><h2>最近任务</h2></div>
            <span class="task-total">{{ tasks.length }} 项</span>
          </div>
          <div v-if="tasksLoading && !tasks.length" class="list-loading"><el-skeleton :rows="5" animated /></div>
          <el-alert v-else-if="tasksError && !tasks.length" :title="tasksError" type="error" :closable="false" show-icon>
            <template #default><button type="button" class="inline-retry" @click="loadTasks">重新加载</button></template>
          </el-alert>
          <div v-else-if="!tasks.length" class="empty-state">
            <span class="empty-mark">∅</span><h3>还没有生成任务</h3>
            <p>在左侧填写第一个演示需求，任务进度会保存在这里。</p>
          </div>
          <div v-else class="task-list">
            <button v-for="task in tasks" :key="task.id" type="button" class="task-row" @click="openTask(task.id)">
              <span class="task-row-accent" :class="task.status.toLowerCase()" />
              <span class="task-row-main">
                <strong>{{ taskTitle(task) }}</strong>
                <small>{{ task.input.slide_count }} 页 · {{ task.input.style }} · {{ formatDateTime(task.created_at) }}</small>
              </span>
              <span class="status-pill" :class="task.status.toLowerCase()">{{ statusLabel(task.status) }}</span>
            </button>
          </div>
          <el-alert v-if="tasksError && tasks.length" :title="tasksError" type="warning" :closable="false" show-icon class="panel-alert list-warning" />
        </section>
      </div>
    </main>

    <main v-else class="workspace detail-workspace">
      <div class="detail-nav">
        <button type="button" class="back-link" @click="goHome"><el-icon><ArrowLeft /></el-icon>返回任务列表</button>
        <button type="button" class="ghost-action" @click="refreshCurrent"><el-icon><Refresh /></el-icon>刷新当前任务</button>
      </div>
      <div v-if="detailLoading && !activeTask" class="surface detail-loading"><el-skeleton :rows="8" animated /></div>
      <el-alert v-else-if="detailError && !activeTask" :title="detailError" type="error" :closable="false" show-icon class="standalone-alert">
        <template #default><button type="button" class="inline-retry" @click="refreshCurrent">重试加载</button></template>
      </el-alert>
      <template v-else-if="activeTask">
        <el-alert v-if="detailError" :title="detailError" type="warning" :closable="false" show-icon class="panel-alert detail-inline-alert" />
        <section class="task-hero surface">
          <div class="task-hero-copy">
            <p class="section-index">TASK · {{ activeTask.id }}</p>
            <h1>{{ taskTitle(activeTask) }}</h1>
            <p>{{ activeTask.input.purpose || STATUS_META[activeTask.status].description }}</p>
            <div class="task-facts">
              <span><b>受众</b>{{ activeTask.input.audience || '未填写' }}</span>
              <span><b>页数</b>{{ activeTask.input.slide_count }} 页</span>
              <span><b>风格</b>{{ activeTask.input.style }}</span>
              <span><b>创建</b>{{ formatDateTime(activeTask.created_at) }}</span>
            </div>
          </div>
          <div class="status-panel">
            <span class="status-orb" :class="activeTask.status.toLowerCase()">
              {{ activeTask.status === 'COMPLETED' ? '✓' : activeTask.status === 'FAILED' ? '!' : activeTask.status === 'INTERRUPTED' ? '×' : '···' }}
            </span>
            <div><small>当前状态</small><strong>{{ statusLabel(activeTask.status) }}</strong><p>{{ STATUS_META[activeTask.status].description }}</p></div>
          </div>
          <div class="progress-track" aria-label="任务进度">
            <div class="progress-value" :class="activeTask.status.toLowerCase()" :style="{ width: `${progressPercent}%` }" />
          </div>
          <ol v-if="progressSteps.length" class="progress-steps">
            <li v-for="step in progressSteps" :key="step.status" :class="step.state"><i /><span>{{ step.label }}</span></li>
          </ol>
        </section>
        <el-alert v-if="activeTask.error_message" :title="activeTask.error_message" type="error" :closable="false" show-icon class="standalone-alert" />
        <section v-if="isRunningStatus(activeTask.status)" class="surface waiting-panel">
          <div class="pulse-ring"><span /></div>
          <div><h2>{{ statusLabel(activeTask.status) }}…</h2><p>{{ STATUS_META[activeTask.status].description }} 页面会自动刷新，也可以手动刷新。</p></div>
        </section>

        <section v-if="outlineDraft" class="surface outline-panel">
          <div class="section-heading outline-heading">
            <div>
              <p class="section-index">PRESENTATION OUTLINE</p><h2>演示大纲</h2>
              <p class="section-description">{{ outlineEditable ? '可直接修改结构，或切换到 JSON 精确编辑。确认后进入页面生成。' : '以下为本次任务已确认的结构化大纲。' }}</p>
            </div>
            <span class="step-badge">{{ outlineDraft.slides.length }} 页</span>
          </div>
          <el-alert v-if="confirmError" :title="confirmError" type="error" :closable="false" show-icon class="panel-alert" />
          <OutlineEditor :model-value="outlineDraft" :editable="outlineEditable" @update:model-value="updateOutline" />
          <div v-if="outlineEditable && outlineErrors.length" class="validation-box" role="alert">
            <strong>确认前还需修正 {{ outlineErrors.length }} 项：</strong>
            <ul><li v-for="message in outlineErrors.slice(0, 5)" :key="message">{{ message }}</li></ul>
          </div>
          <div v-if="outlineEditable" class="confirm-bar">
            <div><strong>{{ outlineConfirmed ? '已提交确认' : '确认后将开始生成页面' }}</strong><p>后续页面的标题、要点和布局都会依据这份大纲生成。</p></div>
            <button type="button" class="primary-action confirm-action" :disabled="confirming || outlineErrors.length > 0" @click="confirmOutline">
              {{ confirming ? '正在提交确认…' : '确认大纲并生成演示' }}
            </button>
          </div>
          <p v-else-if="outlineConfirmed" class="confirmed-note">✓ 大纲已确认</p>
        </section>

        <section v-if="showPresentation" class="surface presentation-panel">
          <div class="section-heading">
            <div><p class="section-index">GENERATED SLIDES</p><h2>生成的页面</h2><p class="section-description">五种受支持布局的结构化内容预览。</p></div>
            <span v-if="slides.length" class="step-badge">{{ slides.length }} 页</span>
          </div>
          <div v-if="presentationLoading" class="slides-loading"><el-skeleton :rows="6" animated /></div>
          <el-alert v-else-if="presentationError" :title="presentationError" type="error" :closable="false" show-icon>
            <template #default>
              <button v-if="activeTask.presentation_id" type="button" class="inline-retry" @click="loadPresentation(activeTask.presentation_id)">重试加载页面</button>
            </template>
          </el-alert>
          <SlideGallery v-else-if="slides.length" :slides="slides" />
          <div v-else-if="activeTask.status === 'COMPLETED'" class="empty-state compact">
            <span class="empty-mark">!</span><h3>尚未返回页面数据</h3><p>任务已完成，但接口没有返回可展示的幻灯片，请刷新任务确认。</p>
          </div>
          <div v-else class="empty-state compact">
            <span class="empty-mark">···</span><h3>页面数据准备中</h3><p>演示文稿生成完成后会自动显示在这里。</p>
          </div>
          <div v-if="currentArtifact" class="download-bar">
            <div class="file-badge">PPTX</div>
            <div class="download-info">
              <strong>{{ currentArtifact.original_filename }}</strong>
              <span>{{ currentArtifact.file_size ? `${Math.max(1, Math.round(currentArtifact.file_size / 1024))} KB · ` : '' }}可编辑 PowerPoint 文件</span>
            </div>
            <a class="primary-action download-action" :href="currentArtifact.download_url || `/api/v1/artifacts/${encodeURIComponent(currentArtifact.id)}/download`" :download="currentArtifact.original_filename">
              <el-icon><Download /></el-icon>下载 PPTX
            </a>
          </div>
          <p v-else-if="activeTask.status === 'COMPLETED' && !presentationLoading" class="artifact-pending-note">
            演示文稿已完成，但当前响应尚未包含产物 ID。请点击“刷新当前任务”获取下载链接。
          </p>
        </section>
      </template>
    </main>

    <footer class="site-footer">
      <span>SlideCraft · Vue 3 × FastAPI</span>
      <span>密钥仅保存在服务端 · 产物通过 Artifact ID 下载</span>
    </footer>
  </div>
</template>
