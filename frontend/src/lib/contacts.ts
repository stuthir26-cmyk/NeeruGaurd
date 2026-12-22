import type { Contact, IssueType } from "../api/neeruguard";

export const ISSUE_TYPES: IssueType[] = ["no_water", "leak", "blocked_gutter", "filter_cleaning", "other"];

/** The first registered person who handles this kind of fault. */
export function contactFor(contacts: Contact[], issue: IssueType): Contact | null {
  return contacts.find((c) => c.issue_types.includes(issue)) ?? null;
}

/** Same rule as normalize_indian_mobile in backend/app/schemas.py. */
export function isIndianMobile(value: string): boolean {
  return /^(?:\+?91|0)?[6-9][0-9]{9}$/.test(value.replace(/[\s().-]/g, ""));
}

/** Opens the reporter's own messaging app with the alert already written. */
export function smsLink(phone: string, message: string): string {
  return `sms:${phone}?body=${encodeURIComponent(message)}`;
}
