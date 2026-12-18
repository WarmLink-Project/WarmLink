// Mirrors the S3 presign policy in section 7.3: image/jpeg, image/png, image/webp, 1 byte to 5 MB.
export const PROOF_ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];
export const PROOF_MAX_BYTES = 5 * 1024 * 1024;

/** Returns an error message, or null if the file is acceptable. */
export function validateProofFile(file) {
  if (!file) return "Choose a photo first.";
  if (!PROOF_ALLOWED_TYPES.includes(file.type)) return "Use a JPEG, PNG or WebP image.";
  if (file.size < 1) return "That file is empty.";
  if (file.size > PROOF_MAX_BYTES) return "Image must be 5 MB or smaller.";
  return null;
}
