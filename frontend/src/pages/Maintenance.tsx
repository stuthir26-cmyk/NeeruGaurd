import { useRef, useState, type FormEvent } from "react";
import PageHeading from "../components/PageHeading";
import JellyRadio from "../components/JellyRadio/JellyRadio";
import { api, type IssueType, type Task, type TaskEvent } from "../api/neeruguard";
import { errorText } from "../lib/errors";
import { formatDate, formatDateTime } from "../lib/format";
import { addDays, newIdempotencyKey, todayIso } from "../lib/series";
import type { PageProps } from "../state";
import type { TaskFilter } from "../types";

const ISSUE_ICONS: Record<IssueType, string> = { blocked_gutter: "⌇", filter_cleaning: "✳", leak: "💧", other: "⌕" };

export default function MaintenancePage({ data, actions }: PageProps) {
  const { copy, building, tasks, token } = data;
  const [filter, setFilter] = useState<TaskFilter>("all");
  const [issueType, setIssueType] = useState<IssueType>("filter_cleaning");
  const [issue, setIssue] = useState("");
  const [assignee, setAssignee] = useState("");
  const [due, setDue] = useState(addDays(todayIso(), 7));
  const [note, setNote] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formStatus, setFormStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);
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
    if (!assignee.trim()) next.assignee = copy.requiredAssignee;
    if (!due) next.due = copy.validationDate;
    setErrors(next);
    if (Object.keys(next).length > 0 || submitting) return;
    setSubmitting(true);
    setFormStatus(null);
    try {
      await api.createTask(building.id, {
        issue_type: issueType, issue: issue.trim(), assignee: assignee.trim(), due_date: due, note: note.trim() || null,
      }, token, idempotencyKey.current);
      idempotencyKey.current = newIdempotencyKey();
      setIssue("");
      setNote("");
      setFormStatus({ kind: "ok", text: copy.taskAdded });
      await actions.refreshTasks();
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
              : visible.map((task) => <TaskItem actions={actions} data={data} key={task.id} task={task} />)}
          </div>
        </section>

        <section className="panel task-form-panel">
          <div className="panel-heading"><div><h2>{copy.addTask}</h2></div></div>
          <form className="field-form" noValidate onSubmit={addTask}>
            <JellyRadio
              label={copy.taskType}
              name="task-type"
              onChange={(v) => { setIssueType(v); idempotencyKey.current = newIdempotencyKey(); }}
              options={(["filter_cleaning", "blocked_gutter", "leak", "other"] as IssueType[]).map((v) => ({ value: v, label: copy[`issue_${v}`] }))}
              value={issueType}
            />
            <TextField error={errors.issue} id="task-issue" label={copy.taskTitle} onChange={(v) => { setIssue(v); idempotencyKey.current = newIdempotencyKey(); }} placeholder={copy.taskTitlePlaceholder} value={issue} />
            <TextField error={errors.assignee} id="task-assignee" label={copy.assignee} onChange={(v) => { setAssignee(v); idempotencyKey.current = newIdempotencyKey(); }} placeholder={copy.assigneePlaceholder} value={assignee} />
            <label className="field">
              <span>{copy.dueDate}</span>
              <input aria-invalid={Boolean(errors.due)} onChange={(e) => { setDue(e.target.value); idempotencyKey.current = newIdempotencyKey(); }} type="date" value={due} />
              {errors.due && <span className="field-error">{errors.due}</span>}
            </label>
            <label className="field">
              <span>{copy.taskNote} <small className="optional">({copy.optional})</small></span>
              <textarea maxLength={1000} onChange={(e) => { setNote(e.target.value); idempotencyKey.current = newIdempotencyKey(); }} rows={2} value={note} />
            </label>
            <button className="button button--primary" disabled={submitting} type="submit">{submitting ? copy.saving : copy.saveTask}</button>
            {formStatus && <span aria-live="polite" className={formStatus.kind === "ok" ? "success-message" : "field-error"}>{formStatus.text}</span>}
          </form>
        </section>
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

function TaskItem({ task, data, actions }: { task: Task } & PageProps) {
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
