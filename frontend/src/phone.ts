// Kenyan phone numbers to E.164 (+2547XXXXXXXX / +2541XXXXXXXX), the cases listed in backend/app/phone.py (07xx, 01xx, 2547xx, +2547xx).
// The backend normalises again; this only helps staff see a clean number while typing.
export function normalizeKePhone(input: string): string {
  const d = input.replace(/[^\d+]/g, "");
  if (/^0[17]\d{8}$/.test(d)) return `+254${d.slice(1)}`;
  if (/^254[17]\d{8}$/.test(d)) return `+${d}`;
  return d;
}

export const isKePhone = (v: string) => /^\+254[17]\d{8}$/.test(v);
