import { createApp } from 'vue'
import { ElAlert, ElButton, ElCard, ElSkeleton, ElTag } from 'element-plus'
import 'element-plus/theme-chalk/base.css'
import 'element-plus/theme-chalk/el-alert.css'
import 'element-plus/theme-chalk/el-button.css'
import 'element-plus/theme-chalk/el-card.css'
import 'element-plus/theme-chalk/el-skeleton.css'
import 'element-plus/theme-chalk/el-tag.css'
import './style.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)

for (const component of [ElAlert, ElButton, ElCard, ElSkeleton, ElTag]) {
  app.use(component)
}

app.use(router).mount('#app')
