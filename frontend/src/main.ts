import { createApp } from 'vue'
import { ElAlert, ElButton, ElCard, ElSkeleton, ElTag } from 'element-plus'
import 'element-plus/dist/index.css'
import './style.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)

for (const component of [ElAlert, ElButton, ElCard, ElSkeleton, ElTag]) {
  app.use(component)
}

app.use(router).mount('#app')
