import { api, USE_MOCK } from './index'

export const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const TYPES = ['image/jpeg', 'image/png', 'image/webp']

// Returns an error message, or '' if the file is acceptable.
export function checkImage(file) {
  if (!TYPES.includes(file.type)) return 'Photos must be JPG, PNG or WEBP.'
  if (file.size > MAX_IMAGE_BYTES) return 'Each photo must be 5 MB or smaller.'
  return ''
}

// purpose: 'REQUEST_EVIDENCE' (requester) or 'DELIVERY_PROOF' (volunteer). Returns the s3 key.
export async function uploadImage(file, purpose) {
  const problem = checkImage(file)
  if (problem) throw new Error(problem)
  const slot = await api.uploads.presign({ purpose, content_type: file.type, file_name: file.name })
  if (!USE_MOCK) {
    const body = new FormData()
    Object.entries(slot.fields).forEach(([k, v]) => body.append(k, v))
    body.append('file', file) // the file must be the last field
    const res = await fetch(slot.upload_url, { method: 'POST', body })
    if (!res.ok) throw new Error('Photo upload failed. Please try again.')
  }
  return slot.s3_key
}
