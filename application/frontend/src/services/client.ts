// Picks the real HTTP/SSE api or the in-memory mock (`npm run dev:mock` → VITE_MOCK=1).
// VITE_MOCK is replaced at build time, so the mock branch is dead code in normal builds.
import * as http from './api'
import * as mock from './mockApi'

type Api = Omit<typeof http, 'ApiError' | 'OUTPUT_IDS'>

export const isMock = import.meta.env.VITE_MOCK === '1'

export const api: Api = isMock ? mock : http
