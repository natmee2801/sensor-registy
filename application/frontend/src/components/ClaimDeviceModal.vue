<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useDevicesStore, type ValidationError } from '@/stores/devices'
import type { PairingSession } from '@/types/device'
import { roomSuggestions, toasts } from '@/lib/pairingUi'

const props = defineProps<{ session: PairingSession | null }>()
const emit = defineEmits<{ (e: 'close'): void }>()

const router = useRouter()
const store = useDevicesStore()

const LOCATION_MAX = 80
const STALE_MS = 30_000

const location = ref('')
const errors = ref<ValidationError[]>([])
const submitting = ref(false)
const input = ref<HTMLInputElement | null>(null)
let returnFocus: HTMLElement | null = null

const nowTick = ref(Date.now())
const clock = setInterval(() => (nowTick.value = Date.now()), 5000)
onBeforeUnmount(() => clearInterval(clock))

watch(
  () => props.session,
  async (s) => {
    if (!s) return
    location.value = ''
    errors.value = []
    returnFocus = document.activeElement as HTMLElement | null
    await nextTick()
    input.value?.focus()
  },
  { immediate: true },
)

// the live session, so a board that goes quiet while the form is open is flagged
const live = computed(() => (props.session ? store.unclaimed[props.session.mac] ?? null : null))
const gone = computed(() => !!props.session && !live.value && !submitting.value)
const stale = computed(
  () => !!live.value && nowTick.value - new Date(live.value.lastSeenAt).getTime() > STALE_MS,
)

const trimmed = computed(() => location.value.trim())
const inUse = computed(() => store.deviceList.map((d) => d.location))
const suggestions = computed(() => roomSuggestions(inUse.value, location.value))
const duplicate = computed(() => !!trimmed.value && inUse.value.includes(trimmed.value))
const locationError = computed(
  () => errors.value.find((e) => e.field === 'location')?.message ?? null,
)
const otherError = computed(() => errors.value.find((e) => e.field !== 'location')?.message ?? null)
const canSubmit = computed(() => !!trimmed.value && !submitting.value && !gone.value)

const pick = (room: string) => {
  location.value = room
  errors.value = []
  input.value?.focus()
}

const handleClose = () => {
  if (submitting.value) return
  emit('close')
  returnFocus?.focus?.()
}

const handleSubmit = async () => {
  if (!props.session || !canSubmit.value) return
  const session = props.session
  submitting.value = true
  try {
    const result = await store.claimDevice(session.mac, location.value)
    if (!result.ok) {
      errors.value = result.errors
      await nextTick()
      input.value?.focus()
      return
    }
    emit('close')
    toasts.dismiss(`pair-${session.mac}`)
    toasts.push({
      key: `claimed-${result.id}`,
      tone: 'success',
      message: `เพิ่มบอร์ด ${result.id} แล้ว`,
      detail: `${trimmed.value} · บอร์ดจะรีสตาร์ทแล้วออนไลน์ในไม่กี่วินาที`,
      action: { label: 'ดูบอร์ด', run: () => router.push({ name: 'device-detail', params: { id: result.id } }) },
    })
    // back to the rail: BoardStage sees the claim, focuses the new board and drops its NodeMCU in
    router.push({ name: 'devices' })
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <Transition name="modal">
    <div v-if="session" class="modal scene-panel" @click.self="handleClose" @keydown.esc="handleClose">
      <div class="modal__panel" role="dialog" aria-modal="true" aria-labelledby="claim-title" aria-describedby="claim-board">
        <header class="modal__head">
          <h2 id="claim-title" class="modal__title">ยืนยันบอร์ด {{ session.proposedId }}</h2>
          <dl id="claim-board" class="modal__facts">
            <div><dt>MAC</dt><dd>{{ session.mac }}</dd></div>
            <div><dt>เฟิร์มแวร์</dt><dd>{{ session.fw }}</dd></div>
            <div>
              <dt>สถานะ</dt>
              <dd class="modal__status" :class="{ 'modal__status--stale': stale || gone }">
                <span class="modal__led" aria-hidden="true" />
                {{ gone ? 'ยืนยันไปแล้วจากที่อื่น' : stale ? 'ไม่ตอบสนอง' : 'รอยืนยัน' }}
              </dd>
            </div>
          </dl>
        </header>

        <p v-if="stale" class="modal__notice" role="status">
          บอร์ดเงียบไปเกิน 30 วิ ยืนยันได้ แต่บอร์ดจะรับค่าเมื่อกลับมาออนไลน์ ตรวจว่ายังเสียบไฟและต่อ Wi-Fi อยู่
        </p>
        <p v-if="gone" class="modal__notice" role="alert">
          บอร์ดนี้ถูกยืนยันจากอีกหน้าจอแล้ว ปิดหน้าต่างนี้แล้วดูในรายการบอร์ด
        </p>

        <form class="modal__form" novalidate @submit.prevent="handleSubmit">
          <div class="modal__field">
            <div class="modal__label-row">
              <label for="claim-location" class="modal__label">บอร์ดนี้อยู่ห้องไหน</label>
              <span class="modal__count" :class="{ 'modal__count--near': location.length > LOCATION_MAX - 10 }">
                {{ location.length }}/{{ LOCATION_MAX }}
              </span>
            </div>
            <input
              id="claim-location"
              ref="input"
              v-model="location"
              class="modal__input"
              :class="{ 'modal__input--error': locationError }"
              type="text"
              autocomplete="off"
              enterkeyhint="done"
              placeholder="เช่น ห้องนอน หรือ โรงรถ"
              :maxlength="LOCATION_MAX"
              :aria-invalid="!!locationError"
              aria-describedby="claim-location-help"
              @input="errors = []"
            />
            <p id="claim-location-help" class="modal__help" :class="{ 'modal__help--error': locationError }" :role="locationError ? 'alert' : undefined">
              <template v-if="locationError">{{ locationError }}</template>
              <template v-else-if="duplicate">มีบอร์ดที่ “{{ trimmed }}” แล้ว ใช้ได้ แต่ตั้งให้ต่างกัน (เช่น “{{ trimmed }} 2”) จะค้นหาง่ายกว่า</template>
              <template v-else>ชื่อห้องจะขึ้นบนจอ OLED ของบอร์ด และใช้ค้นหาในรายการ</template>
            </p>

            <div v-if="suggestions.length" class="modal__chips" role="group" aria-label="ห้องที่ใช้บ่อย">
              <button
                v-for="room in suggestions"
                :key="room"
                type="button"
                class="modal__chip"
                @click="pick(room)"
              >
                {{ room }}
              </button>
            </div>
          </div>

          <p v-if="otherError" class="modal__help modal__help--error" role="alert">{{ otherError }}</p>

          <div class="modal__actions">
            <button type="button" class="modal__button" :disabled="submitting" @click="handleClose">ยกเลิก</button>
            <button type="submit" class="modal__button modal__button--primary" :disabled="!canSubmit" :aria-busy="submitting">
              <span v-if="submitting" class="modal__spinner" aria-hidden="true" />
              {{ submitting ? 'กำลังยืนยัน…' : 'ยืนยันอุปกรณ์' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </Transition>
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

.modal__facts {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 1.25rem;
  margin-top: 0.5rem;
  font-size: var(--fs-small);
}
.modal__facts dt {
  color: var(--c-fibreglass);
}
.modal__facts dd {
  margin: 0;
  font-variant-numeric: tabular-nums;
}
.modal__status {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}
.modal__led {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: #6fd3ff;
  box-shadow: 0 0 6px #6fd3ff;
}
.modal__status--stale {
  color: var(--c-fibreglass);
}
.modal__status--stale .modal__led {
  background: var(--c-dead);
  box-shadow: none;
}
.modal__notice {
  padding: 0.6rem 0.75rem;
  font-size: var(--fs-small);
  background: var(--surface-inset);
  border-left: 2px solid var(--c-copper);
  border-radius: var(--radius-sm);
}
.modal__label-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
}
.modal__count {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
  font-variant-numeric: tabular-nums;
}
.modal__count--near {
  color: var(--c-filament);
}
.modal__help {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}
.modal__help--error {
  color: var(--c-danger);
}
.modal__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin-top: 0.2rem;
}
.modal__chip {
  font: inherit;
  font-size: var(--fs-small);
  min-height: 2.25rem;
  padding: 0.25rem 0.75rem;
  color: var(--c-silk);
  background: transparent;
  border: 1px solid var(--edge-strong);
  border-radius: 999px;
  cursor: pointer;
}
.modal__chip:hover {
  border-color: var(--c-copper);
}
.modal__chip:focus-visible,
.modal__button:focus-visible {
  outline: 2px solid var(--c-copper);
  outline-offset: 2px;
}
.modal__button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
}
.modal__button--primary:disabled {
  cursor: not-allowed;
}
.modal__spinner {
  width: 0.9rem;
  height: 0.9rem;
  border: 2px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: modal-spin 0.7s linear infinite;
}
@keyframes modal-spin {
  to {
    transform: rotate(360deg);
  }
}
@media (prefers-reduced-motion: no-preference) {
  .modal-enter-active,
  .modal-leave-active {
    transition: opacity var(--dur-quick) var(--ease-out);
  }
  .modal-enter-active .modal__panel,
  .modal-leave-active .modal__panel {
    transition: transform var(--dur-quick) var(--ease-out);
  }
  .modal-enter-from,
  .modal-leave-to {
    opacity: 0;
  }
  .modal-enter-from .modal__panel {
    transform: translateY(0.75rem) scale(0.98);
  }
}
@media (max-width: 640px) {
  .modal {
    align-items: flex-end;
    padding: 0;
  }
  .modal__panel {
    max-width: none;
    border-radius: var(--radius-md) var(--radius-md) 0 0;
    border-left: 1px solid var(--edge-strong);
    border-top: 3px solid var(--c-copper);
    padding-bottom: calc(1.4rem + env(safe-area-inset-bottom));
  }
}
</style>
