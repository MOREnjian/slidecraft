<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Refresh } from '@element-plus/icons-vue'

import { getHealth, type HealthResponse } from '../api/health'

const health = ref<HealthResponse | null>(null)
const loading = ref(false)
const errorMessage = ref('')

async function loadHealth(): Promise<void> {
  loading.value = true
  errorMessage.value = ''

  try {
    health.value = await getHealth()
  } catch {
    health.value = null
    errorMessage.value = '暂时无法连接 FastAPI 服务，请确认后端已从 8000 端口启动。'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadHealth()
})
</script>

<template>
  <main class="page-shell">
    <section class="intro">
      <p class="eyebrow">SLIDECRAFT · STAGE 0</p>
      <h1>把想法整理成一份真正可编辑的演示文稿</h1>
      <p class="lead">
        当前页面用于验证 Vue 3 与 FastAPI 的本地联调。生成工作流将在后续阶段逐步接入。
      </p>
    </section>

    <el-card class="status-card" shadow="never">
      <template #header>
        <div class="card-header">
          <div>
            <span class="card-title">后端连接状态</span>
            <p class="card-subtitle">GET /api/v1/health</p>
          </div>
          <el-button
            :icon="Refresh"
            :loading="loading"
            circle
            aria-label="重新检查后端状态"
            @click="loadHealth"
          />
        </div>
      </template>

      <el-skeleton v-if="loading && !health" :rows="3" animated />

      <el-alert
        v-else-if="errorMessage"
        :title="errorMessage"
        type="error"
        :closable="false"
        show-icon
      />

      <div v-else-if="health" class="status-grid">
        <div>
          <span class="label">状态</span>
          <el-tag type="success" effect="dark" round>{{ health.status }}</el-tag>
        </div>
        <div>
          <span class="label">服务</span>
          <strong>{{ health.service }}</strong>
        </div>
        <div>
          <span class="label">版本</span>
          <strong>{{ health.version }}</strong>
        </div>
        <div>
          <span class="label">环境</span>
          <strong>{{ health.environment }}</strong>
        </div>
      </div>
    </el-card>

    <section class="roadmap" aria-label="后续阶段">
      <article>
        <span>01</span>
        <h2>结构化大纲</h2>
        <p>用 Pydantic 校验模型输出，让人工确认成为可恢复的业务状态。</p>
      </article>
      <article>
        <span>02</span>
        <h2>页面规划</h2>
        <p>在 LangGraph 单工作流中完成内容规划、校验与有限修复。</p>
      </article>
      <article>
        <span>03</span>
        <h2>确定性渲染</h2>
        <p>由 Python 将可信数据映射成可编辑的 PowerPoint 元素。</p>
      </article>
    </section>
  </main>
</template>
