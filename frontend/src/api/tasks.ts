import axios from 'axios'

import { http } from './http'

export const LAYOUT_LABELS = {
  TITLE: '标题页',
  BULLET_LIST: '要点列表',
  TWO_COLUMN: '双栏内容',
  IMAGE_TEXT: '图文混排',
  CHART: '数据图表',
} as const

export type LayoutType = keyof typeof LAYOUT_LABELS
export type TaskStatus =
  | 'QUEUED'
  | 'ANALYZING'
  | 'AWAITING_OUTLINE_CONFIRMATION'
  | 'GENERATING'
  | 'VALIDATING'
  | 'EXPORTING'
  | 'COMPLETED'
  | 'FAILED'
  | 'INTERRUPTED'

export interface PresentationRequest {
  topic: string
  audience: string
  purpose: string
  slide_count: number
  style: string
}

export interface OutlineSlide {
  slide_index: number
  title: string
  key_message: string
  layout_type: LayoutType
  key_points: string[]
}

export interface PresentationOutline {
  title: string
  audience: string
  purpose: string
  narrative: string
  slides: OutlineSlide[]
}

export interface ChartSeries {
  name: string
  values: number[]
}

export interface Slide {
  id: string
  presentation_id: string
  slide_index: number
  layout_type: LayoutType
  title: string
  content: Record<string, unknown>
  validation_status: string
  validation_messages: string[]
  updated_at?: string
}

export interface Artifact {
  id: string
  presentation_id?: string
  original_filename: string
  file_size?: number
  created_at?: string
  download_url?: string
}

export interface Presentation {
  id: string
  task_id?: string
  title: string
  audience?: string
  purpose?: string
  theme?: string
  slide_count?: number
  status?: string
  slides?: Slide[]
  artifact?: Artifact
  artifacts?: Artifact[]
}

export interface Task {
  id: string
  status: TaskStatus
  input: PresentationRequest
  outline?: PresentationOutline
  presentation_id?: string
  presentation?: Presentation
  artifact?: Artifact
  error_message?: string
  created_at?: string
  updated_at?: string
  started_at?: string
  finished_at?: string
}

export type JsonObject = Record<string, unknown>

const LAYOUT_TYPES = Object.keys(LAYOUT_LABELS) as LayoutType[]
const TASK_STATUSES: TaskStatus[] = [
  'QUEUED',
  'ANALYZING',
  'AWAITING_OUTLINE_CONFIRMATION',
  'GENERATING',
  'VALIDATING',
  'EXPORTING',
  'COMPLETED',
  'FAILED',
  'INTERRUPTED',
]

function asObject(value: unknown): JsonObject | null {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
    ? (value as JsonObject)
    : null
}

function firstValue(root: JsonObject, keys: string[]): unknown {
  for (const key of keys) {
    const value = root[key]
    if (value !== undefined && value !== null) {
      return value
    }
  }
  return undefined
}

function asString(value: unknown): string | undefined {
  if (typeof value === 'string') {
    const trimmed = value.trim()
    return trimmed || undefined
  }
  if (typeof value === 'number') {
    return String(value)
  }
  return undefined
}

function asNumber(value: unknown): number | undefined {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return value
  }
  if (typeof value === 'string' && value.trim()) {
    const parsed = Number(value)
    return Number.isFinite(parsed) ? parsed : undefined
  }
  return undefined
}

function parseJson(value: unknown): unknown {
  if (typeof value !== 'string') {
    return value
  }
  try {
    return JSON.parse(value) as unknown
  } catch {
    return value
  }
}

function unwrapRecord(value: unknown, keys: string[]): JsonObject {
  let current = asObject(value)
  for (let depth = 0; depth < 3 && current; depth += 1) {
    if (keys.some((key) => current?.[key] !== undefined)) {
      const nested = asObject(firstValue(current, keys))
      if (nested) {
        current = nested
        continue
      }
    }
    const data = asObject(current.data)
    if (data) {
      current = data
      continue
    }
    break
  }
  return current ?? {}
}

function extractArray(value: unknown, keys: string[]): unknown[] {
  if (Array.isArray(value)) {
    return value
  }
  const root = asObject(value)
  if (!root) {
    return []
  }
  for (const key of keys) {
    const candidate = root[key]
    if (Array.isArray(candidate)) {
      return candidate
    }
    const nested = asObject(candidate)
    if (nested && Array.isArray(nested.items)) {
      return nested.items
    }
  }
  const data = root.data
  if (Array.isArray(data)) {
    return data
  }
  const dataObject = asObject(data)
  if (dataObject) {
    for (const key of keys) {
      if (Array.isArray(dataObject[key])) {
        return dataObject[key] as unknown[]
      }
    }
  }
  return []
}

function normalizeLayout(value: unknown): LayoutType {
  const normalized = asString(value)?.toUpperCase()
  return LAYOUT_TYPES.find((layout) => layout === normalized) ?? 'BULLET_LIST'
}

function normalizeStatus(value: unknown): TaskStatus {
  const normalized = asString(value)?.toUpperCase()
  return TASK_STATUSES.find((status) => status === normalized) ?? 'QUEUED'
}

function normalizeStringList(value: unknown): string[] {
  const parsed = parseJson(value)
  if (Array.isArray(parsed)) {
    return parsed.map((item) => asString(item) ?? '').filter(Boolean)
  }
  if (typeof parsed === 'string') {
    return parsed
      .split(/\r?\n/)
      .map((item) => item.trim())
      .filter(Boolean)
  }
  return []
}

export function normalizeRequest(value: unknown): PresentationRequest {
  const root = unwrapRecord(value, ['input', 'request', 'requirements'])
  return {
    topic: asString(firstValue(root, ['topic', 'title', 'subject'])) ?? '',
    audience: asString(root.audience) ?? '',
    purpose: asString(root.purpose) ?? '',
    slide_count: asNumber(firstValue(root, ['slide_count', 'slideCount', 'page_count'])) ?? 8,
    style: asString(firstValue(root, ['style', 'theme'])) ?? '简洁商务',
  }
}

export function cloneOutline(outline: PresentationOutline): PresentationOutline {
  return {
    ...outline,
    slides: outline.slides.map((slide) => ({
      ...slide,
      key_points: [...slide.key_points],
    })),
  }
}

export function normalizeOutline(value: unknown): PresentationOutline | undefined {
  const parsed = parseJson(value)
  const root = asObject(parsed)
  if (!root) {
    return undefined
  }
  const slidesValue = firstValue(root, ['slides', 'outline_slides'])
  const slideItems = Array.isArray(slidesValue) ? slidesValue : []
  if (!slideItems.length) {
    return undefined
  }
  return {
    title: asString(firstValue(root, ['title', 'deck_title'])) ?? '未命名演示文稿',
    audience: asString(root.audience) ?? '',
    purpose: asString(root.purpose) ?? '',
    narrative: asString(firstValue(root, ['narrative', 'storyline'])) ?? '',
    slides: slideItems.map((item, index) => {
      const slide = asObject(item) ?? {}
      return {
        slide_index: asNumber(firstValue(slide, ['slide_index', 'slideIndex', 'index'])) ?? index,
        title: asString(slide.title) ?? `第 ${index + 1} 页`,
        key_message: asString(firstValue(slide, ['key_message', 'keyMessage', 'message'])) ?? '',
        layout_type: normalizeLayout(firstValue(slide, ['layout_type', 'layoutType', 'layout'])),
        key_points: normalizeStringList(firstValue(slide, ['key_points', 'keyPoints', 'points'])),
      }
    }),
  }
}

export function parseOutlineJson(text: string): PresentationOutline {
  const parsed = parseJson(text)
  const outline = normalizeOutline(parsed)
  if (!outline) {
    throw new Error('JSON 必须包含非空的 slides 数组。')
  }
  return outline
}

export function validateOutline(outline: PresentationOutline): string[] {
  const errors: string[] = []
  const requireText = (value: string, label: string, max: number): void => {
    if (!value.trim()) {
      errors.push(`${label}不能为空。`)
    } else if (value.trim().length > max) {
      errors.push(`${label}不能超过 ${max} 个字符。`)
    }
  }

  requireText(outline.title, '演示标题', 200)
  requireText(outline.audience, '目标受众', 200)
  requireText(outline.purpose, '演示目的', 500)
  requireText(outline.narrative, '叙事逻辑', 1500)
  if (!outline.slides.length) {
    errors.push('至少需要一页大纲。')
  }
  if (outline.slides.length > 50) {
    errors.push('大纲不能超过 50 页。')
  }
  outline.slides.forEach((slide, index) => {
    const position = `第 ${index + 1} 页`
    if (slide.slide_index !== index) {
      errors.push(`${position}的 slide_index 必须为 ${index}（从 0 连续递增）。`)
    }
    requireText(slide.title, `${position}标题`, 200)
    requireText(slide.key_message, `${position}核心信息`, 500)
    if (!slide.key_points.length) {
      errors.push(`${position}至少需要一个要点。`)
    }
    if (slide.key_points.length > 6) {
      errors.push(`${position}不能超过 6 个要点。`)
    }
    slide.key_points.forEach((point, pointIndex) => {
      if (!point.trim()) {
        errors.push(`${position}的第 ${pointIndex + 1} 个要点不能为空。`)
      } else if (point.trim().length > 200) {
        errors.push(`${position}的第 ${pointIndex + 1} 个要点不能超过 200 个字符。`)
      }
    })
  })
  return errors
}

function normalizeArtifact(value: unknown): Artifact | undefined {
  if (typeof value === 'string' && value.trim()) {
    return {
      id: value.trim(),
      original_filename: 'slidecraft.pptx',
      download_url: `/api/v1/artifacts/${encodeURIComponent(value.trim())}/download`,
    }
  }
  const root = asObject(value)
  if (!root) {
    return undefined
  }
  const id = asString(firstValue(root, ['id', 'artifact_id', 'artifactId']))
  if (!id) {
    return undefined
  }
  const filename =
    asString(firstValue(root, ['original_filename', 'originalFilename', 'filename', 'name'])) ??
    'slidecraft.pptx'
  return {
    id,
    presentation_id: asString(firstValue(root, ['presentation_id', 'presentationId'])),
    original_filename: filename,
    file_size: asNumber(firstValue(root, ['file_size', 'fileSize', 'size'])),
    created_at: asString(firstValue(root, ['created_at', 'createdAt'])),
    download_url:
      asString(firstValue(root, ['download_url', 'downloadUrl', 'url'])) ??
      `/api/v1/artifacts/${encodeURIComponent(id)}/download`,
  }
}

function contentFromSlide(root: JsonObject): JsonObject {
  const parsedContent = parseJson(root.content ?? root.content_json ?? root.contentJson)
  const content = asObject(parsedContent)
  if (content) {
    return content
  }
  return root
}

function normalizeSlide(value: unknown, fallbackIndex: number): Slide | undefined {
  const root = unwrapRecord(value, ['slide'])
  const id = asString(root.id) ?? `slide-${fallbackIndex}`
  if (!Object.keys(root).length) {
    return undefined
  }
  return {
    id,
    presentation_id: asString(firstValue(root, ['presentation_id', 'presentationId'])) ?? '',
    slide_index:
      asNumber(firstValue(root, ['slide_index', 'slideIndex', 'index', 'page_number'])) ??
      fallbackIndex,
    layout_type: normalizeLayout(firstValue(root, ['layout_type', 'layoutType', 'layout'])),
    title: asString(root.title) ?? '',
    content: contentFromSlide(root),
    validation_status:
      asString(firstValue(root, ['validation_status', 'validationStatus']))?.toUpperCase() ??
      'PENDING',
    validation_messages: normalizeStringList(
      firstValue(root, ['validation_messages', 'validationMessages', 'messages']),
    ),
    updated_at: asString(firstValue(root, ['updated_at', 'updatedAt'])),
  }
}

function normalizeSlides(value: unknown): Slide[] {
  return extractArray(value, ['slides', 'items'])
    .map((item, index) => normalizeSlide(item, index))
    .filter((slide): slide is Slide => slide !== undefined)
    .sort((left, right) => left.slide_index - right.slide_index)
}

export function normalizePresentation(value: unknown): Presentation | undefined {
  const root = unwrapRecord(value, ['presentation'])
  const id = asString(firstValue(root, ['id', 'presentation_id', 'presentationId']))
  if (!id) {
    return undefined
  }
  const slides = normalizeSlides(root)
  const artifactItems = Array.isArray(root.artifacts)
    ? root.artifacts
        .map(normalizeArtifact)
        .filter((item): item is Artifact => item !== undefined)
    : []
  const artifact = normalizeArtifact(firstValue(root, ['artifact', 'final_artifact', 'file'])) ??
    artifactItems[0]
  return {
    id,
    task_id: asString(firstValue(root, ['task_id', 'taskId'])),
    title: asString(firstValue(root, ['title', 'name'])) ?? '未命名演示文稿',
    audience: asString(root.audience),
    purpose: asString(root.purpose),
    theme: asString(firstValue(root, ['theme', 'style'])),
    slide_count: asNumber(firstValue(root, ['slide_count', 'slideCount'])),
    status: asString(root.status)?.toUpperCase(),
    slides: slides.length ? slides : undefined,
    artifact,
    artifacts: artifactItems.length ? artifactItems : undefined,
  }
}

export function normalizeTask(value: unknown): Task {
  const root = unwrapRecord(value, ['task'])
  const input = normalizeRequest(firstValue(root, ['input', 'request']) ?? root)
  const presentation = normalizePresentation(root.presentation)
  const slides = normalizeSlides(root)
  if (presentation && slides.length && !presentation.slides) {
    presentation.slides = slides
  }
  const artifactsValue = root.artifacts
  const firstArtifact = Array.isArray(artifactsValue)
    ? artifactsValue.map(normalizeArtifact).find((item) => item !== undefined)
    : undefined
  const artifact =
    normalizeArtifact(
      firstValue(root, ['artifact', 'final_artifact', 'final_artifact_id', 'artifact_id']),
    ) ?? firstArtifact
  const presentationId =
    asString(firstValue(root, ['presentation_id', 'presentationId'])) ?? presentation?.id
  return {
    id: asString(firstValue(root, ['id', 'task_id', 'taskId'])) ?? '',
    status: normalizeStatus(root.status),
    input,
    outline: normalizeOutline(firstValue(root, ['outline', 'outline_json', 'outlineJson'])),
    presentation_id: presentationId,
    presentation,
    artifact,
    error_message: asString(firstValue(root, ['error_message', 'errorMessage', 'message'])),
    created_at: asString(firstValue(root, ['created_at', 'createdAt'])),
    updated_at: asString(firstValue(root, ['updated_at', 'updatedAt'])),
    started_at: asString(firstValue(root, ['started_at', 'startedAt'])),
    finished_at: asString(firstValue(root, ['finished_at', 'finishedAt'])),
  }
}

export function taskTitle(task: Task): string {
  return task.input.topic || task.outline?.title || '未命名任务'
}

export function isRunningStatus(status: TaskStatus): boolean {
  return ['QUEUED', 'ANALYZING', 'GENERATING', 'VALIDATING', 'EXPORTING'].includes(status)
}

export function formatDateTime(value?: string): string {
  if (!value) {
    return '时间未知'
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return new Intl.DateTimeFormat('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function getErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const root = asObject(error.response?.data)
    const nestedError = asObject(root?.error)
    const direct =
      asString(nestedError?.message) ??
      asString(root?.message) ??
      asString(root?.detail) ??
      asString(error.message)
    if (direct) {
      return direct
    }
    const details = root?.detail
    if (Array.isArray(details)) {
      const messages = details
        .map((item) => asString(asObject(item)?.msg))
        .filter((item): item is string => Boolean(item))
      if (messages.length) {
        return messages.join('；')
      }
    }
    if (!error.response) {
      return '无法连接服务，请确认后端已启动后重试。'
    }
  }
  if (error instanceof Error && error.message) {
    return error.message
  }
  return fallback
}

export async function listTasks(): Promise<Task[]> {
  const response = await http.get<unknown>('/tasks')
  return extractArray(response.data, ['items', 'tasks', 'results']).map(normalizeTask)
}

export async function createTask(payload: PresentationRequest): Promise<Task> {
  const response = await http.post<unknown>('/tasks', payload)
  return normalizeTask(response.data)
}

export async function getTask(taskId: string): Promise<Task> {
  const response = await http.get<unknown>(`/tasks/${encodeURIComponent(taskId)}`)
  return normalizeTask(response.data)
}

export async function confirmTaskOutline(
  taskId: string,
  outline: PresentationOutline,
): Promise<Task | undefined> {
  const response = await http.post<unknown>(
    `/tasks/${encodeURIComponent(taskId)}/confirm-outline`,
    { outline },
  )
  const raw = asObject(response.data)
  if (!raw || typeof response.data !== 'object') {
    return undefined
  }
  const taskCandidate = unwrapRecord(response.data, ['task'])
  const hasTaskShape =
    'status' in taskCandidate &&
    ('id' in taskCandidate || 'task_id' in taskCandidate || 'taskId' in taskCandidate)
  return hasTaskShape ? normalizeTask(response.data) : undefined
}

export async function getPresentation(presentationId: string): Promise<Presentation> {
  const response = await http.get<unknown>(
    `/presentations/${encodeURIComponent(presentationId)}`,
  )
  const presentation = normalizePresentation(response.data)
  if (!presentation) {
    throw new Error('演示文稿响应缺少 id。')
  }
  return presentation
}

export async function getPresentationSlides(presentationId: string): Promise<Slide[]> {
  const response = await http.get<unknown>(
    `/presentations/${encodeURIComponent(presentationId)}/slides`,
  )
  return normalizeSlides(response.data)
}

