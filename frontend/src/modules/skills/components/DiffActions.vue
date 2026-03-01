<template>
  <div class="diff-actions" data-testid="diff-actions">
    <template v-if="!isEditing">
      <Button variant="danger" @click="$emit('reject')" data-testid="reject-btn">
        <Icon name="x" />
        {{ t('common.reject') }}
      </Button>
      <Button variant="secondary" @click="$emit('edit')" data-testid="edit-btn">
        <Icon name="edit" />
        {{ t('common.edit') }}
      </Button>
      <Button variant="primary" @click="$emit('confirm')" data-testid="confirm-btn">
        <Icon name="check" />
        {{ t('common.confirm') }}
      </Button>
    </template>
    
    <template v-else>
      <Button variant="secondary" @click="$emit('cancel-edit')" data-testid="cancel-edit-btn">
        {{ t('common.cancel') }}
      </Button>
      <Button variant="primary" @click="$emit('confirm')" data-testid="save-confirm-btn">
        <Icon name="check" />
        {{ t('common.saveAndConfirm') }}
      </Button>
    </template>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from '@/composables/useI18n'
import Button from '@/components/ui/Button.vue'
import Icon from '@/components/ui/Icon.vue'

interface Props {
  isEditing: boolean
}

defineProps<Props>()

defineEmits<{
  (e: 'confirm'): void
  (e: 'reject'): void
  (e: 'edit'): void
  (e: 'cancel-edit'): void
}>()

const { t } = useI18n()
</script>

<style scoped lang="scss">
.diff-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--spacing-md, 12px);
  padding-top: var(--spacing-md, 16px);
  border-top: 1px solid var(--border-color, #e5e5e5);
}
</style>
