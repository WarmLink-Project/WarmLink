import { useEffect, useRef, useState } from "react";
import { Camera, CheckCircle2, Loader2 } from "lucide-react";
import { PROOF_ALLOWED_TYPES, validateProofFile } from "./internal/proofFile.js";

/**
 * Proof-of-delivery photo picker. UI only: it never talks to the API.
 * Frontend supplies onSubmit(file), which should presign (purpose DELIVERY_PROOF), POST to S3
 * and then PATCH the delivery to DELIVERED with the returned proof_key.
 * onSubmit must resolve on success and throw on failure (the message is shown to the user).
 *
 * @param {(file: File) => Promise<void>} onSubmit
 * @param {boolean} disabled
 * @param {string}  submitLabel  default "Upload proof and mark delivered"
 */
export default function ProofUpload({ onSubmit, disabled = false, submitLabel = "Upload proof and mark delivered" }) {
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [error, setError] = useState(null);
  const [phase, setPhase] = useState("idle"); // idle | uploading | done
  const inputRef = useRef(null);

  useEffect(() => {
    if (!file) { setPreviewUrl(null); return undefined; }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const onPick = (e) => {
    const picked = e.target.files?.[0] ?? null;
    setPhase("idle");
    if (!picked) { setFile(null); setError(null); return; }
    const problem = validateProofFile(picked);
    setError(problem);
    setFile(problem ? null : picked);
  };

  const submit = async () => {
    const problem = validateProofFile(file);
    if (problem) { setError(problem); return; }
    setPhase("uploading");
    setError(null);
    try {
      await onSubmit(file);
      setPhase("done");
    } catch (err) {
      setPhase("idle");
      setError(err?.message || "Upload failed. Please try again.");
    }
  };

  const busy = phase === "uploading";

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-gray-200 p-4" data-testid="proof-upload">
      <label className="flex cursor-pointer items-center gap-2 text-sm font-medium">
        <Camera size={18} />
        <span>Photo of delivery</span>
        <input
          ref={inputRef}
          type="file"
          accept={PROOF_ALLOWED_TYPES.join(",")}
          capture="environment"
          onChange={onPick}
          disabled={disabled || busy}
          data-testid="proof-input"
          className="ml-2 text-xs"
        />
      </label>
      {previewUrl && <img src={previewUrl} alt="Delivery proof preview" className="max-h-48 w-auto rounded border object-contain" />}
      {error && <p role="alert" className="text-sm text-red-700" data-testid="proof-error">{error}</p>}
      {phase === "done" && (
        <p role="status" className="flex items-center gap-1 text-sm text-green-700"><CheckCircle2 size={16} /> Proof uploaded.</p>
      )}
      <button
        type="button"
        onClick={submit}
        disabled={disabled || busy || !file || phase === "done"}
        className="inline-flex w-fit items-center gap-2 rounded-md bg-gray-900 px-4 py-2 text-sm text-white disabled:opacity-50"
      >
        {busy && <Loader2 className="animate-spin" size={16} />}
        {busy ? "Uploading…" : submitLabel}
      </button>
    </div>
  );
}
