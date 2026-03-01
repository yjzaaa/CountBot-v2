<template>
  <div id="app">
    <router-view v-if="$route.path !== '/'" />
    <ChatWindow v-else />
    <Toast ref="toastRef" />
    <GlobalConfirmDialog />
    
    <!-- Skill Diff Modal -->
    <SkillDiffModal
      v-model="skillDiff.isVisible"
      :diff-data="skillDiff.diffData"
      :is-editing="skillDiff.isEditing"
      v-model:edited-content="skillDiff.editedContent"
      @confirm="skillDiff.handleConfirm"
      @reject="skillDiff.handleReject"
      @edit="skillDiff.startEdit"
      @cancel-edit="skillDiff.cancelEdit"
      @close="skillDiff.closeModal"
    />
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, provide, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ChatWindow from './modules/chat/ChatWindow.vue'
import Toast from '@/components/ui/Toast.vue'
import GlobalConfirmDialog from '@/components/GlobalConfirmDialog.vue'
import { useTheme } from '@/composables/useTheme'
import { useToast } from '@/composables/useToast'
import axios from 'axios'

// Skill Diff
import { SkillDiffModal, useSkillDiff, type SkillDiffData } from '@/modules/skills'

// const _route = useRoute()
const router = useRouter()
const { initTheme } = useTheme()
const toastRef = ref()

// 安全警告标志：远程访问已开启但未设置密码
const showSecurityWarning = ref(false)
provide('showSecurityWarning', showSecurityWarning)

onMounted(async () => {
  initTheme()

  // 远程访问认证检查
  try {
    const { data } = await axios.get('/api/auth/status')
    if (!data.is_local && !data.authenticated) {
      // 远程访问且未认证 → 跳转登录
      router.replace('/login')
    } else if (data.remote_access_enabled && !data.auth_enabled) {
      // 远程访问已开启但未设置密码 → 显示安全警告（不阻塞）
      showSecurityWarning.value = true
    }
  } catch {
    // auth 接口不可用时不阻塞（可能是旧版本后端）
  }
  
  // 连接 Skill Diff WebSocket
  connectSkillDiffWebSocket()
  
  // 添加测试事件监听（用于 E2E 测试）
  window.addEventListener('test:show-skill-diff', ((e: CustomEvent) => {
    skillDiff.handleDiffRequest(e.detail as SkillDiffData)
  }) as EventListener)
})

// ============ Skill Diff WebSocket ============
const skillDiffWs = ref<WebSocket | null>(null)
const skillDiffWsConnected = ref(false)

// Skill Diff 状态管理
const skillDiff = useSkillDiff((event: string, data: unknown) => {
  // WebSocket 发送函数
  if (skillDiffWs.value && skillDiffWs.value.readyState === WebSocket.OPEN) {
    skillDiffWs.value.send(JSON.stringify({ event, data }))
  }
})

function connectSkillDiffWebSocket() {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const wsUrl = `${protocol}//${window.location.host}/ws/skill-diff`
  
  skillDiffWs.value = new WebSocket(wsUrl)
  
  // 暴露 WebSocket 到全局（用于测试）
  ;(window as any).__SKILL_DIFF_WS__ = skillDiffWs.value
  
  skillDiffWs.value.onopen = () => {
    skillDiffWsConnected.value = true
    ;(window as any).__SKILL_DIFF_WS_CONNECTED__ = true
    console.log('[SkillDiff] WebSocket connected')
  }
  
  skillDiffWs.value.onmessage = (event) => {
    try {
      const message = JSON.parse(event.data)
      const { event: msgEvent, data } = message
      
      if (msgEvent === 'skill:diff_request') {
        // 收到 diff 请求
        skillDiff.handleDiffRequest(data as SkillDiffData)
      } else if (msgEvent === 'skill:diff_ack') {
        console.log('[SkillDiff] Response acknowledged:', data)
      } else if (msgEvent === 'error') {
        console.error('[SkillDiff] Server error:', data)
      }
    } catch (error) {
      console.error('[SkillDiff] Failed to parse message:', error)
    }
  }
  
  skillDiffWs.value.onerror = (error) => {
    console.error('[SkillDiff] WebSocket error:', error)
    skillDiffWsConnected.value = false
    ;(window as any).__SKILL_DIFF_WS_CONNECTED__ = false
  }
  
  skillDiffWs.value.onclose = () => {
    skillDiffWsConnected.value = false
    ;(window as any).__SKILL_DIFF_WS_CONNECTED__ = false
    console.log('[SkillDiff] WebSocket closed, reconnecting in 5s...')
    // 5秒后重连
    setTimeout(connectSkillDiffWebSocket, 5000)
  }
}

onUnmounted(() => {
  if (skillDiffWs.value) {
    skillDiffWs.value.close()
  }
})
</script>

<style>
#app {
  width: 100%;
  height: 100vh;
  overflow: hidden;
}
</style>
