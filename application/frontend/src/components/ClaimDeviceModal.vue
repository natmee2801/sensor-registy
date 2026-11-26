<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useDevicesStore, type ValidationError } from '@/stores/devices'
import type { PairingSession } from '@/types/device'

const props = defineProps<{ session: PairingSession | null }>()
const emit = defineEmits<{ (e: 'close'): void }>()

const router = useRouter()
const store = useDevicesStore()

const location = ref('')
const errors = ref<ValidationError[]>([])
const submitted = ref(false)
const submitting = ref(false)

watch(
  () => props.session,
  (s) => {
    if (s) {
      location.value = ''
      errors.value = []
      submitted.value = false
    }
  },
)

const locationError = computed(
  () => errors.value.find((e) => e.field === 'location')?.message ?? null,
)

const handleClose = () => {
  if (submitting.value) return
  emit('close')
}

const handleSubmit = async () => {
  if (!props.session || submitting.value) return
  submitted.value = true
  submitting.value = true
  try {
    const result = await store.claimDevice(props.session.mac, location.value)
    if (!result.ok) {
      errors.value = result.errors
      return
    }
    emit('close')
    // back to the rail: BoardStage sees the claim, focuses the new board and drops its NodeMCU in
    router.push({ name: 'devices' })
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div v-if="session" class="modal scene-panel" @click.self="handleClose">
    <div class="modal__panel" role="dialog" aria-modal="true" aria-labelledby="claim-title">
      <header class="modal__head">
        <h2 id="claim-title" class="modal__title">ยืนยันบอร์ด {{ session.proposedId }}</h2>
        <p class="modal__mac">MAC {{ session.mac }}</p>
      </header>

      <form class="modal__form" @submit.prevent="handleSubmit">
        <label class="modal__field">
          <span class="modal__label">บอร์ดนี้อยู่ห้องไหน</span>
          <input
            v-model="location"
            class="modal__input"
            :class="{ 'modal__input--error': submitted && locationError }"
            type="text"
            autocomplete="off"
            placeholder="เช่น ห้องนอน หรือ โรงรถ"
            maxlength="80"
            autofocus
          />
          <span v-if="submitted && locationError" class="modal__error" role="alert">
            {{ locationError }}
          </span>
          <span v-else class="modal__hint">ใช้ชื่อนี้ค้นหาบอร์ดในหน้ารายการ</span>
        </label>

        <div class="modal__actions">
          <button
            type="button"
            class="modal__button"
            :disabled="submitting"
            @click="handleClose"
          >
            ยกเลิก
          </button>
          <button
            type="submit"
            class="modal__button modal__button--primary"
            :disabled="submitting"
          >
            {{ submitting ? 'กำลังยืนยัน…' : 'ยืนยันอุปกรณ์' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<style scoped>
.modal {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  background: rgb(5 16 12 / 0.7);
}

.modal__panel {
  width: 100%;
  max-width: 26rem;
  display: grid;
  gap: 1.1rem;
  padding: 1.4rem;
  background: var(--surface-panel);
  border: 1px solid var(--edge-strong);
  border-left: 3px solid var(--c-copper);
  border-radius: var(--radius-md);
  color: var(--c-silk);
}

.modal__title {
  font-size: var(--fs-2);
  font-weight: 700;
  line-height: 1.25;
  overflow-wrap: anywhere;
}

.modal__mac {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
  font-variant-numeric: tabular-nums;
}

.modal__form {
  display: grid;
  gap: 1.1rem;
}

.modal__field {
  display: grid;
  gap: 0.35rem;
}

.modal__label {
  font-weight: 500;
}

.modal__input {
  font: inherit;
  min-height: 2.75rem;
  padding: 0.45rem 0.75rem;
  color: var(--c-silk);
  background: var(--surface-inset);
  border: 1px solid var(--edge-strong);
  border-radius: var(--radius-sm);
}

.modal__input:focus {
  outline: none;
  border-color: var(--c-copper);
}

.modal__input--error {
  border-color: var(--c-danger);
}

.modal__hint {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}

.modal__error {
  font-size: var(--fs-small);
  color: var(--c-danger);
}

.modal__actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
}

.modal__button {
  font: inherit;
  font-weight: 500;
  min-height: 2.75rem;
  padding: 0.45rem 1.1rem;
  color: var(--c-silk);
  background: transparent;
  border: 1px solid var(--edge-strong);
  border-radius: var(--radius-sm);
  cursor: pointer;
}

.modal__button--primary {
  color: var(--c-filament);
  background: var(--copper-tint);
  border-color: var(--c-copper);
  font-weight: 700;
}

.modal__button:disabled {
  opacity: 0.5;
  cursor: progress;
}
</style>
