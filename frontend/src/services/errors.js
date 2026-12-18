export class ApiError extends Error {
  constructor(code, message, details = [], status = 0) { super(message); Object.assign(this, { name: 'ApiError', code, details, status }) }
}
