import { useText } from "../language";
/** Avoid sending a question while the user is composing Japanese text. */

import type { Ref } from "react";

type QuestionFormProps = {
  inputRef: Ref<HTMLTextAreaElement>;
  question: string;
  disabled: boolean;
  isRunning: boolean;
  submitLabel: string;
  onQuestionChange: (question: string) => void;
  onSubmit: () => void;
  onCancel: () => void;
};

export function QuestionForm({
  inputRef,
  question,
  disabled,
  isRunning,
  submitLabel,
  onQuestionChange,
  onSubmit,
  onCancel,
}: QuestionFormProps) {
  const t = useText();
  const canSubmit = !disabled && question.trim().length > 0;

  return (
    <form
      className="question-form"
      onSubmit={(event) => {
        event.preventDefault();
        if (canSubmit) {
          onSubmit();
        }
      }}
    >
      <label htmlFor="question" className="sr-only">
        {t("Ask about your documents")}
      </label>
      <p className="privacy-note" id="question-notice">
        {t(
          "Questions go to the OpenAI API along with recent messages, excerpts, images and tool results as needed. Charges apply. Questions, answers and source references are saved in SQLite on this computer. Do not enter personal or confidential information.",
        )}
      </p>
      <textarea
        ref={inputRef}
        id="question"
        aria-describedby="question-notice"
        value={question}
        maxLength={2_000}
        rows={3}
        disabled={disabled}
        placeholder={t("Ask a question, e.g. How do DS-110 and DS-120 differ?")}
        onChange={(event) => onQuestionChange(event.target.value)}
        onKeyDown={(event) => {
          // Enter can confirm an IME conversion. Shift+Enter still inserts a newline.
          if (
            event.key === "Enter" &&
            !event.shiftKey &&
            !event.nativeEvent.isComposing &&
            canSubmit
          ) {
            event.preventDefault();
            onSubmit();
          }
        }}
      />
      <div className="form-footer">
        <div className="form-hints">
          <span className="question-shortcut">
            {t("Enter to send · Shift+Enter for a new line")}
          </span>
          <span>{question.length.toLocaleString("en-US")} / 2,000</span>
        </div>
        <button
          aria-describedby={isRunning ? undefined : "question-notice"}
          type={isRunning ? "button" : "submit"}
          className={isRunning ? "cancel-run-button" : undefined}
          disabled={isRunning ? false : !canSubmit}
          onClick={isRunning ? onCancel : undefined}
        >
          {submitLabel}
        </button>
      </div>
    </form>
  );
}
