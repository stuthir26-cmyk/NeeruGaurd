import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import PageHeading from "../components/PageHeading";
import JellyRadio from "../components/JellyRadio/JellyRadio";
import ContactsPanel from "../components/ContactsPanel";
import { api, type AlertChannel, type AlertSetup, type Contact, type IssueType, type Task, type TaskAlert, type TaskEvent } from "../api/neeruguard";
import { errorText } from "../lib/errors";
import { formatDate, formatDateTime } from "../lib/format";
import { ISSUE_TYPES, contactFor, smsLink } from "../lib/contacts";
import { addDays, newIdempotencyKey, todayIso } from "../lib/series";
import type { PageProps } from "../state";
import type { TaskFilter } from "../types";

const ISSUE_ICONS: Record<IssueType, string> = { no_water: "🚱", blocked_gutter: "⌇", filter_cleaning: "✳", leak: "💧", other: "⌕" };

export default function MaintenancePage({ data, actions }: PageProps) {
  const { copy, building, tasks, token } = data;
  const [filter, setFilter] = useState<TaskFilter>("all");
  const [issueType, setIssueType] = useState<IssueType>("no_water");
  const [issue, setIssue] = useState("");
  const [assignee, setAssignee] = useState("");
  const [due, setDue] = useState(addDays(todayIso(), 7));
  const [note, setNote] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formStatus, setFormStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [alerts, setAlerts] = useState<TaskAlert[]>([]);
  const [setup, setSetup] = useState<AlertSetup | null>(null);
  const [contactsError, setContactsError] = useState("");
  // null = follow the fault type; "" = the person chose to alert nobody.
  const [pickedId, setPickedId] = useState<string | null>(null);
  const contact = pickedId === null
    ? contactFor(contacts, issueType)
    : contacts.find((c) => c.id === pickedId) ?? null;

  const channelOff = contact && setup
    ? (["sms", "call"] as AlertChannel[]).find((c) => !setup[c] && (contact.channel === c || contact.channel === "both"))
    : undefined;

  const refreshAlerts = useCallback(async () => {
    try {
      const [people, sent, ready] = await Promise.all([
        api.listContacts(building.id, token), api.listAlerts(building.id, token), api.alertSetup(),
      ]);
      setContacts(people);
      setAlerts(sent);
      setSetup(ready);
      setContactsError("");
    } catch (error) {
      setContactsError(errorText(error, copy));
    }
  }, [building.id, token, copy]);
  useEffect(() => { void refreshAlerts(); }, [refreshAlerts]);

  // One key per task being written: a double click or a retry after a dropped connection
  // sends the same key, and the server returns the first task instead of a duplicate.
  const idempotencyKey = useRef(newIdempotencyKey());

  const visible = tasks
    .filter((task) => filter === "all" || (filter === "done" ? task.status === "done" : task.status !== "done"))
    .sort((a, b) => (a.status === "done" ? 1 : 0) - (b.status === "done" ? 1 : 0) || a.due_date.localeCompare(b.due_date));
  const openCount = tasks.filter((task) => task.status !== "done").length;

  async function addTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next: Record<string, string> = {};
    if (!issue.trim()) next.issue = copy.requiredTask;
    if (!contact && !assignee.trim()) next.assignee = copy.requiredAssignee;
    if (!due) next.due = copy.validationDate;
    setErrors(next);
    if (Object.keys(next).length > 0 || submitting) return;
    setSubmitting(true);
    setFormStatus(null);
    try {
      await api.createTask(building.id, {
        issue_type: issueType, issue: issue.trim(), assignee: contact?.name ?? assignee.trim(), due_date: due,
        note: note.trim() || null, contact_id: contact?.id ?? null,
      }, token, idempotencyKey.current);
      idempotencyKey.current = newIdempotencyKey();
      setIssue("");
      setNote("");
      setPickedId(null);
      setFormStatus({ kind: "ok", text: contact ? copy.faultReported : copy.taskAdded });
      await Promise.all([actions.refreshTasks(), refreshAlerts()]);
    } catch (error) {
      setFormStatus({ kind: "error", text: errorText(error, copy) });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <PageHeading description={copy.maintenanceIntro} title={copy.maintenanceTitle} />
      <div className="content-grid content-grid--maintenance">
        <section className="panel tasks-panel">
          <div className="panel-heading">
            <div><h2>{copy.taskList}</h2></div>
            <span className="task-count">{openCount} {copy.openLower}</span>
          </div>
          <JellyRadio
            className="filter-radio"
            hideLabel
            label={copy.taskList}
            name="task-filter"
            onChange={setFilter}
            options={[
              { value: "all", label: copy.allTasks },
              { value: "open", label: copy.openTasksFilter },
              { value: "done", label: copy.doneTasks },
            ]}
            value={filter}
          />
          <div aria-live="polite" className="task-list">
            {visible.length === 0
              ? <p className="empty-table">{copy.noTasks}</p>
              : visible.map((task) => (
                <TaskItem
                  actions={actions}
                  alerts={alerts.filter((a) => a.task_id === task.id)}
                  contacts={contacts}
                  data={data}
                  key={task.id}
                  onAlerted={refreshAlerts}
                  task={task}
                />
              ))}
          </div>
        </section>

        <div className="maintenance-side">
        <section className="panel task-form-panel">
          <div className="panel-heading"><div><h2>{copy.addTask}</h2></div></div>
          <form className="field-form" noValidate onSubmit={addTask}>
            <JellyRadio
              label={copy.taskType}
              name="task-type"
              onChange={(v) => { setIssueType(v); setPickedId(null); idempotencyKey.current = newIdempotencyKey(); }}
              options={ISSUE_TYPES.map((v) => ({ value: v, label: copy[`issue_${v}`] }))}
              value={issueType}
            />
            <TextField error={errors.issue} id="task-issue" label={copy.taskTitle} onChange={(v) => { setIssue(v); idempotencyKey.current = newIdempotencyKey(); }} placeholder={copy.taskTitlePlaceholder} value={issue} />
            <label className="field">
              <span>{copy.whoAlerted}</span>
              <select onChange={(e) => { setPickedId(e.target.value); idempotencyKey.current = newIdempotencyKey(); }} value={contact?.id ?? ""}>
                {contacts.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.role})</option>)}
                <option value="">{copy.nobodyAlerted}</option>
              </select>
              {channelOff
                ? <span className="field-help field-help--warn">{copy[`alertsOff_${channelOff}`]}</span>
                : contact
                ? <span className="field-help">{contact.name} {copy[`alertHint_${contact.channel}`]}</span>
                : pickedId === null && !contactsError && <span className="field-help">{copy.noContactForIssue}</span>}
            </label>
            {!contact && <TextField error={errors.assignee} id="task-assignee" label={copy.assignee} onChange={(v) => { setAssignee(v); idempotencyKey.current = newIdempotencyKey(); }} placeholder={copy.assigneePlaceholder} value={assignee} />}
            <label className="field">
              <span>{copy.dueDate}</span>
              <input aria-invalid={Boolean(errors.due)} onChange={(e) => { setDue(e.target.value); idempotencyKey.current = newIdempotencyKey(); }} type="date" value={due} />
              {errors.due && <span className="field-error">{errors.due}</span>}
            </label>
            <label className="field">
              <span>{copy.taskNote} <small className="optional">({copy.optional})</small></span>
              <textarea maxLength={1000} onChange={(e) => { setNote(e.target.value); idempotencyKey.current = newIdempotencyKey(); }} rows={2} value={note} />
            </label>
            <button className="button button--primary" disabled={submitting} type="submit">{submitting ? copy.saving : contact ? copy.reportAndAlert : copy.saveTask}</button>
            {formStatus && <span aria-live="polite" className={formStatus.kind === "ok" ? "success-message" : "field-error"}>{formStatus.text}</span>}
          </form>
        </section>
        <ContactsPanel contacts={contacts} data={data} loadError={contactsError} onChanged={refreshAlerts} setup={setup} />
        </div>
      </div>
    </>
  );
}

function TextField({ id, label, value, onChange, placeholder, error }: { id: string; label: string; value: string; onChange: (v: string) => void; placeholder?: string; error?: string }) {
  return (
    <label className="field">
      <span>{label}</span>
      <input aria-describedby={error ? `${id}-error` : undefined} aria-invalid={Boolean(error)} id={id} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} value={value} />
      {error && <span className="field-error" id={`${id}-error`}>{error}</span>}
    </label>
  );
}

function TaskItem({ task, data, actions, alerts, contacts, onAlerted }: {
  task: Task; alerts: TaskAlert[]; contacts: Contact[]; onAlerted: () => Promise<void>;
} & PageProps) {
  const { copy, locale, building, token } = data;
  const [completing, setCompleting] = useState(false);
  const [note, setNote] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [events, setEvents] = useState<TaskEvent[] | null>(null);
  const done = task.status === "done";

  async function patch(status: "in_progress" | "done") {
    if (status === "done" && photo && !consent) {
      setError(copy.photoConsentNeeded);
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api.patchTask(building.id, task.id, { status, note: status === "done" ? note.trim() || null : undefined }, token);
      if (status === "done" && photo) await api.uploadTaskPhoto(building.id, task.id, photo, token);
      setCompleting(false);
      await actions.refreshTasks();
      if (events) setEvents(await api.taskEvents(building.id, task.id));
    } catch (err) {
      setError(errorText(err, copy));
    } finally {
      setBusy(false);
    }
  }

  // Try the person alerted last; otherwise whoever handles this kind of fault.
  const lastAlert = alerts[alerts.length - 1];
  const contact = contacts.find((c) => c.id === lastAlert?.contact_id) ?? contactFor(contacts, task.issue_type);
  // Only the latest attempt per channel matters here.
  const latest = (["sms", "call"] as AlertChannel[])
    .map((channel) => alerts.filter((a) => a.channel === channel).pop())
    .filter((a): a is TaskAlert => a !== undefined);
  const unsent = latest.some((a) => a.status !== "accepted");

  async function alertNow() {
    if (!contact) return;
    setBusy(true);
    setError("");
    try {
      await api.sendAlert(building.id, task.id, contact.id, token);
      await onAlerted();
    } catch (err) {
      setError(errorText(err, copy));
    } finally {
      setBusy(false);
    }
  }

  async function toggleHistory() {
    if (events) { setEvents(null); return; }
    try {
      setEvents(await api.taskEvents(building.id, task.id));
    } catch (err) {
      setError(errorText(err, copy));
    }
  }

  return (
    <article className={`task-item${done ? " task-item--done" : ""}`}>
      <span className={`task-type-icon task-type-icon--${task.issue_type}`} aria-hidden="true">{ISSUE_ICONS[task.issue_type]}</span>
      <div className="task-item__body">
        <div className="task-item__top">
          <span className={`task-status task-status--${task.status}`}>{copy[`status_${task.status}`]}</span>
          <span className="task-date">{copy.dueDate}: {formatDate(task.due_date, locale)}</span>
        </div>
        <h3>{task.issue}</h3>
        <span className="task-type-label">{copy[`issue_${task.issue_type}`]} · {copy.assignee}: {task.assignee}</span>
        {task.note && <p className="task-note">{task.note}</p>}
        {done && (
          <p className="task-note task-note--evidence">
            {task.completed_at && <>{copy.completedAt} {formatDateTime(task.completed_at, locale)} · </>}
            {copy.evidence}: {task.evidence === "user-reported completion" ? copy.userReported : task.evidence ?? copy.none}
            {task.photo_ref && <> · {copy.photoStored}</>}
          </p>
        )}

        {latest.map((a) => (
          <p className={`task-note task-alert task-alert--${a.status}`} key={a.id}>
            {copy[`channel_${a.channel}`]} {copy.alertTo} {a.contact_name}: {copy[`alert_${a.status}`]}
            {a.error && <> ({a.error})</>} · {formatDateTime(a.created_at, locale)}
          </p>
        ))}
        {!done && contact && (
          <div className="inline-actions">
            <button className="text-button task-complete" disabled={busy} onClick={alertNow} type="button">
              {lastAlert ? copy.alertAgain : `${copy.alertSomeone} ${contact.name}`}
            </button>
            {unsent && lastAlert && (
              <>
                <a className="text-button task-complete" href={smsLink(contact.phone, lastAlert.message)}>{copy.textFromPhone}</a>
                <a className="text-button task-complete" href={`tel:${contact.phone}`}>{copy.callFromPhone}</a>
              </>
            )}
          </div>
        )}

        {!done && completing ? (
          <div className="completion-form">
            <label className="field">
              <span>{copy.completionNotes}</span>
              <textarea onChange={(e) => setNote(e.target.value)} placeholder={copy.notesPlaceholder} rows={2} value={note} />
            </label>
            <label className="field">
              <span>{copy.photo} <small className="optional">({copy.optional})</small></span>
              <input accept="image/jpeg,image/png,image/webp" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} type="file" />
            </label>
            {photo && (
              <label className="check-field">
                <input checked={consent} onChange={(e) => setConsent(e.target.checked)} type="checkbox" />
                <span>{copy.photoConsent}</span>
              </label>
            )}
            <div className="inline-actions">
              <button className="button button--primary button--small" disabled={busy} onClick={() => patch("done")} type="button">{copy.markDone}</button>
              <button className="button button--quiet button--small" disabled={busy} onClick={() => setCompleting(false)} type="button">{copy.cancel}</button>
            </div>
          </div>
        ) : !done ? (
          <div className="inline-actions">
            <button className="text-button task-complete" onClick={() => { setCompleting(true); setNote(""); }} type="button">{copy.markDone}</button>
            {task.status === "open" && (
              <button className="text-button task-complete" disabled={busy} onClick={() => patch("in_progress")} type="button">{copy.startTask}</button>
            )}
          </div>
        ) : null}

        <button aria-expanded={Boolean(events)} className="text-button task-history-toggle" onClick={toggleHistory} type="button">
          {events ? copy.hideHistory : copy.showHistory}
        </button>
        {events && (
          <ol className="task-history">
            {events.map((ev) => (
              <li key={ev.id}>
                <strong>{ev.from_status ? `${copy[`status_${ev.from_status}`] ?? ev.from_status} → ` : ""}{copy[`status_${ev.to_status}`] ?? ev.to_status}</strong>
                <span>{formatDateTime(ev.created_at, locale)}</span>
                {ev.note && <span>{ev.note}</span>}
              </li>
            ))}
          </ol>
        )}
        {error && <p className="field-error" role="alert">{error}</p>}
      </div>
    </article>
  );
}
