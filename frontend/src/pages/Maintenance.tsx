import { useState, type FormEvent } from "react";
import type { Copy, Locale, MaintenanceTask, TaskFilter } from "../types";
import PageHeading from "../components/PageHeading";
import JellyRadio from "../components/JellyRadio/JellyRadio";
import { formatDate, formatLitres } from "../lib/format";

interface MaintenanceProps {
  copy: Copy;
  locale: Locale;
  tasks: MaintenanceTask[];
  onTasksChange: (tasks: MaintenanceTask[]) => void;
}

type TaskType = MaintenanceTask["type"];
type EvidenceType = NonNullable<MaintenanceTask["evidenceType"]>;

export default function MaintenancePage({
  copy,
  locale,
  tasks,
  onTasksChange,
}: MaintenanceProps) {
  const [filter, setFilter] = useState<TaskFilter>("all");
  const [taskType, setTaskType] = useState<TaskType>("inspection");
  const [title, setTitle] = useState("");
  const [due, setDue] = useState(new Date().toISOString().slice(0, 10));
  const [evidenceType, setEvidenceType] = useState<EvidenceType>("photo");
  const [meterReading, setMeterReading] = useState("");
  const [meterDate, setMeterDate] = useState(new Date().toISOString().slice(0, 10));
  const [formError, setFormError] = useState("");
  const [dateError, setDateError] = useState("");
  const [meterError, setMeterError] = useState("");
  const [meterDateError, setMeterDateError] = useState("");
  const [notice, setNotice] = useState("");
  const [completingId, setCompletingId] = useState<number | null>(null);
  const [completionNote, setCompletionNote] = useState("");

  const visibleTasks = tasks.filter((task) => filter === "all" || task.status === filter);

  function addTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) {
      setFormError(copy.requiredTask);
      return;
    }
    if (!due) {
      setDateError(copy.validationDate);
      return;
    }
    if (evidenceType === "meter" && (!meterReading || !Number.isFinite(Number(meterReading)) || Number(meterReading) < 0)) {
      setMeterError(copy.validationRequired);
      return;
    }
    if (evidenceType === "meter" && !meterDate) {
      setMeterDateError(copy.validationDate);
      return;
    }
    setMeterError("");
    setMeterDateError("");
    const task: MaintenanceTask = {
      id: Date.now(),
      title: title.trim(),
      type: taskType,
      due,
      status: "due",
      notes: "",
      evidenceType,
      ...(evidenceType === "meter"
        ? { meterReadingL: Number(meterReading), meterReadingDate: meterDate }
        : {}),
    };
    onTasksChange([task, ...tasks]);
    setTitle("");
    setNotice(copy.taskAdded);
    setFormError("");
    setMeterReading("");
  }

  function finishTask(id: number) {
    onTasksChange(
      tasks.map((task) =>
        task.id === id
          ? { ...task, status: "done", notes: completionNote.trim() }
          : task,
      ),
    );
    setCompletingId(null);
    setCompletionNote("");
  }

  return (
    <>
      <PageHeading description={copy.maintenanceIntro} title={copy.maintenanceTitle} />
      <div className="content-grid content-grid--maintenance">
        <section className="panel tasks-panel">
          <div className="panel-heading">
            <div><p className="eyebrow">{copy.demo}</p><h2>{copy.taskList}</h2></div>
            <span className="task-count">{tasks.filter((task) => task.status === "due").length} {copy.due.toLowerCase()}</span>
          </div>
          <JellyRadio
            className="filter-radio"
            label={copy.taskList}
            name="task-filter"
            onChange={setFilter}
            options={[
              { value: "all", label: copy.allTasks },
              { value: "due", label: copy.dueTasks },
              { value: "done", label: copy.doneTasks },
            ]}
            value={filter}
          />
          <div aria-live="polite" className="task-list">
            {visibleTasks.length === 0 ? (
              <p className="empty-table">{copy.noTasks}</p>
            ) : visibleTasks.map((task) => (
              <article className={`task-item${task.status === "done" ? " task-item--done" : ""}`} key={task.id}>
                <span className={`task-type-icon task-type-icon--${task.type}`} aria-hidden="true">
                  {task.type === "inspection" ? "⌕" : task.type === "cleaning" ? "✳" : "⌁"}
                </span>
                <div className="task-item__body">
                  <div className="task-item__top">
                    <span className={`task-status task-status--${task.status}`}>{task.status === "done" ? copy.completed : copy.due}</span>
                    <span className="task-date">{copy.dueDate}: {formatDate(task.due, locale)}</span>
                  </div>
                  <h3>{task.title}</h3>
                  <span className="task-type-label">{copy[task.type]}</span>
                  {task.meterReadingL !== undefined && task.meterReadingDate && (
                    <p className="task-note">
                      {copy.meterReading}: {formatLitres(task.meterReadingL, locale)} · {formatDate(task.meterReadingDate, locale)}
                    </p>
                  )}
                  {task.notes && <p className="task-note">{task.notes}</p>}
                  {task.status === "due" && completingId === task.id ? (
                    <div className="completion-form">
                      <label className="field">
                        <span>{copy.completionNotes}</span>
                        <textarea
                          onChange={(event) => setCompletionNote(event.target.value)}
                          placeholder={copy.notesPlaceholder}
                          rows={2}
                          value={completionNote}
                        />
                      </label>
                      <div className="inline-actions">
                        <button className="button button--primary button--small" onClick={() => finishTask(task.id)} type="button">{copy.complete}</button>
                        <button className="button button--quiet button--small" onClick={() => setCompletingId(null)} type="button">{copy.allTasks}</button>
                      </div>
                    </div>
                  ) : task.status === "due" ? (
                    <button className="text-button task-complete" onClick={() => { setCompletingId(task.id); setCompletionNote(""); }} type="button">
                      {copy.complete}<span aria-hidden="true"> →</span>
                    </button>
                  ) : null}
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="panel task-form-panel">
          <div className="panel-heading">
            <div><p className="eyebrow">{copy.demo}</p><h2>{copy.addTask}</h2></div>
            <span className="panel-icon" aria-hidden="true">＋</span>
          </div>
          <form className="field-form" noValidate onSubmit={addTask}>
            <JellyRadio
              label={copy.taskType}
              name="task-type"
              onChange={setTaskType}
              options={[
                { value: "inspection", label: copy.inspection },
                { value: "cleaning", label: copy.cleaning },
                { value: "repair", label: copy.repair },
              ]}
              value={taskType}
            />
            <label className="field">
              <span>{copy.taskTitle}</span>
              <input
                aria-describedby={formError ? "task-title-error" : undefined}
                aria-invalid={Boolean(formError)}
                onChange={(event) => { setTitle(event.target.value); setFormError(""); }}
                placeholder={copy.taskTitlePlaceholder}
                value={title}
              />
              {formError && <span className="field-error" id="task-title-error">{formError}</span>}
            </label>
            <label className="field">
              <span>{copy.dueDate}</span>
              <input
                aria-describedby={dateError ? "due-date-error" : undefined}
                aria-invalid={Boolean(dateError)}
                onChange={(event) => { setDue(event.target.value); setDateError(""); }}
                type="date"
                value={due}
              />
              {dateError && <span className="field-error" id="due-date-error">{dateError}</span>}
            </label>
            <JellyRadio
              label={copy.evidenceCategory}
              name="evidence-type"
              onChange={setEvidenceType}
              options={[
                { value: "photo", label: copy.photo },
                { value: "receipt", label: copy.receipt },
                { value: "meter", label: copy.meterReading },
                { value: "other", label: copy.otherEvidence },
              ]}
              value={evidenceType}
            />
            {evidenceType === "meter" && (
              <>
                <label className="field">
                  <span>{copy.meterValue}</span>
                  <div className={`input-with-unit${meterError ? " has-error" : ""}`}>
                    <input
                      aria-describedby={meterError ? "meter-value-error" : undefined}
                      aria-invalid={Boolean(meterError)}
                      min="0"
                      onChange={(event) => { setMeterReading(event.target.value); setMeterError(""); }}
                      step="1"
                      type="number"
                      value={meterReading}
                    />
                    <span>{copy.litres}</span>
                  </div>
                  {meterError && <span className="field-error" id="meter-value-error">{meterError}</span>}
                </label>
                <label className="field">
                  <span>{copy.meterDate}</span>
                  <input
                    aria-describedby={meterDateError ? "meter-date-error" : undefined}
                    aria-invalid={Boolean(meterDateError)}
                    onChange={(event) => { setMeterDate(event.target.value); setMeterDateError(""); }}
                    type="date"
                    value={meterDate}
                  />
                  {meterDateError && <span className="field-error" id="meter-date-error">{meterDateError}</span>}
                </label>
              </>
            )}
            <button aria-describedby="evidence-unavailable" className="button button--quiet evidence-button" disabled type="button">
              <span aria-hidden="true">＋</span> {copy.addEvidence}
            </button>
            <p className="field-help" id="evidence-unavailable">{copy.evidenceUnavailable}</p>
            <button className="button button--primary" type="submit">{copy.saveTask}<span aria-hidden="true"> →</span></button>
            {notice && <span aria-live="polite" className="success-message">{notice}</span>}
          </form>
        </section>
      </div>
    </>
  );
}
