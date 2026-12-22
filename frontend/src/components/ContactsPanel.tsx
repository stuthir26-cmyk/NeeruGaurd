import { useState, type FormEvent } from "react";
import { api, type AlertChannel, type AlertSetup, type Contact, type IssueType } from "../api/neeruguard";
import { ISSUE_TYPES, isIndianMobile } from "../lib/contacts";
import { errorText } from "../lib/errors";
import type { AppData } from "../state";
import JellyRadio from "./JellyRadio/JellyRadio";

interface Props {
  data: AppData;
  contacts: Contact[];
  setup: AlertSetup | null;
  loadError: string;
  onChanged: () => Promise<void>;
}

const PLUMBER_ISSUES: IssueType[] = ["no_water", "leak"];

export default function ContactsPanel({ data, contacts, setup, loadError, onChanged }: Props) {
  const { copy, building, token } = data;
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState("");
  const [role, setRole] = useState("");
  const [phone, setPhone] = useState("");
  const [channel, setChannel] = useState<Contact["channel"]>("sms");
  const [issues, setIssues] = useState<IssueType[]>(PLUMBER_ISSUES);
  const [consent, setConsent] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [status, setStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [removingId, setRemovingId] = useState<string | null>(null);

  // Only warn about a channel that someone on the list depends on.
  const missing = (["sms", "call"] as AlertChannel[]).filter(
    (c) => setup && !setup[c] && contacts.some((p) => p.channel === c || p.channel === "both"),
  );

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next: Record<string, string> = {};
    if (!name.trim()) next.name = copy.contactNameNeeded;
    if (!role.trim()) next.role = copy.contactRoleNeeded;
    if (!isIndianMobile(phone)) next.phone = copy.contactPhoneInvalid;
    if (issues.length === 0) next.issues = copy.contactIssuesNeeded;
    if (!consent) next.consent = copy.contactConsentNeeded;
    setErrors(next);
    if (Object.keys(next).length > 0 || busy) return;
    setBusy(true);
    setStatus(null);
    try {
      await api.createContact(building.id, { name: name.trim(), role: role.trim(), phone, channel, issue_types: issues, consent }, token);
      setName(""); setRole(""); setPhone(""); setChannel("sms"); setIssues(PLUMBER_ISSUES); setConsent(false);
      setAdding(false);
      setStatus({ kind: "ok", text: copy.contactSaved });
      await onChanged();
    } catch (error) {
      setStatus({ kind: "error", text: errorText(error, copy) });
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    setBusy(true);
    setStatus(null);
    try {
      await api.deleteContact(building.id, id, token);
      setRemovingId(null);
      await onChanged();
    } catch (error) {
      setStatus({ kind: "error", text: errorText(error, copy) });
    } finally {
      setBusy(false);
    }
  }

  const field = (key: string, label: string, value: string, set: (v: string) => void, placeholder: string, type = "text") => (
    <label className="field">
      <span>{label}</span>
      <input
        aria-describedby={errors[key] ? `contact-${key}-error` : undefined}
        aria-invalid={Boolean(errors[key])}
        id={`contact-${key}`}
        onChange={(e) => set(e.target.value)}
        placeholder={placeholder}
        type={type}
        value={value}
      />
      {errors[key] && <span className="field-error" id={`contact-${key}-error`}>{errors[key]}</span>}
    </label>
  );

  return (
    <section className="panel task-form-panel contacts-panel">
      <div className="panel-heading"><div><h2>{copy.contactsTitle}</h2><p className="muted">{copy.contactsIntro}</p></div></div>
      {loadError && <p className="field-error" role="alert">{loadError}</p>}
      {missing.map((c) => <p className="field-help field-help--warn" key={c}>{copy[`alertsOff_${c}`]}</p>)}
      {contacts.length === 0 && !loadError && <p className="field-help">{copy.noContacts}</p>}
      <ul className="contact-list">
        {contacts.map((c) => (
          <li key={c.id}>
            <strong>{c.name} <small>{c.role}</small></strong>
            <span>{c.phone} · {copy[`channel_${c.channel}`]}</span>
            <span className="field-help">{c.issue_types.map((v) => copy[`issue_${v}`]).join(", ")}</span>
            <div className="inline-actions">
              {removingId === c.id ? (
                <>
                  <span>{copy.confirmRemove}</span>
                  <button className="text-button" disabled={busy} onClick={() => remove(c.id)} type="button">{copy.removeContact}</button>
                  <button className="text-button" onClick={() => setRemovingId(null)} type="button">{copy.cancel}</button>
                </>
              ) : (
                <button aria-label={`${copy.removeContact}: ${c.name}`} className="text-button" onClick={() => setRemovingId(c.id)} type="button">{copy.removeContact}</button>
              )}
            </div>
          </li>
        ))}
      </ul>

      {adding ? (
        <form className="field-form" noValidate onSubmit={save}>
          {field("name", copy.contactName, name, setName, copy.contactNamePlaceholder)}
          {field("role", copy.contactRole, role, setRole, copy.contactRolePlaceholder)}
          {field("phone", copy.contactPhone, phone, setPhone, copy.contactPhonePlaceholder, "tel")}
          <JellyRadio
            label={copy.contactChannel}
            name="contact-channel"
            onChange={setChannel}
            options={(["sms", "call", "both"] as Contact["channel"][]).map((v) => ({ value: v, label: copy[`channel_${v}`] }))}
            value={channel}
          />
          <fieldset className="contact-issues">
            <legend>{copy.contactIssues}</legend>
            {ISSUE_TYPES.map((v) => (
              <label className="check-field" key={v}>
                <input checked={issues.includes(v)} onChange={(e) => setIssues((list) => (e.target.checked ? [...list, v] : list.filter((x) => x !== v)))} type="checkbox" />
                <span>{copy[`issue_${v}`]}</span>
              </label>
            ))}
            {errors.issues && <span className="field-error">{errors.issues}</span>}
          </fieldset>
          <div>
            <label className="check-field">
              <input aria-invalid={Boolean(errors.consent)} checked={consent} onChange={(e) => setConsent(e.target.checked)} type="checkbox" />
              <span>{copy.contactConsent}</span>
            </label>
            {errors.consent && <span className="field-error">{errors.consent}</span>}
          </div>
          <div className="inline-actions">
            <button className="button button--primary" disabled={busy} type="submit">{busy ? copy.saving : copy.saveContact}</button>
            <button className="button button--quiet" onClick={() => { setAdding(false); setErrors({}); }} type="button">{copy.cancel}</button>
          </div>
        </form>
      ) : (
        <button className="button button--quiet" onClick={() => { setAdding(true); setStatus(null); }} type="button">{copy.addContact}</button>
      )}
      {status && <span aria-live="polite" className={status.kind === "ok" ? "success-message" : "field-error"}>{status.text}</span>}
    </section>
  );
}
