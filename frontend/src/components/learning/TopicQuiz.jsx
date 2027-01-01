import React, { useState } from "react";
import api from "../../services/api";

export default function TopicQuiz({ topic, progress, onQuizComplete }) {
  const [answers, setAnswers] = useState(new Array(topic.quiz.length).fill(null));
  const [submitted, setSubmitted] = useState(false);
  const [results, setResults] = useState(null);
  const [score, setScore] = useState(0);
  const [submitting, setSubmitting] = useState(false);

  const handleSelectOption = (qIndex, oIndex) => {
    if (submitted) return;
    const newAnswers = [...answers];
    newAnswers[qIndex] = oIndex;
    setAnswers(newAnswers);
  };

  const handleSubmit = async () => {
    if (answers.includes(null)) {
      alert("Please answer all questions before submitting.");
      return;
    }
    
    setSubmitting(true);
    try {
      const response = await api.post("/learning/quiz", {
        topicId: topic.topicId,
        answers
      });
      setResults(response.data.data.results);
      setScore(response.data.data.score);
      setSubmitted(true);
      if (onQuizComplete) {
        onQuizComplete(response.data.data.progress);
      }
    } catch (error) {
      console.error("Quiz submission failed", error);
      alert("Failed to submit quiz. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-surface rounded-2xl p-6 sm:p-8 shadow-soft border border-border mt-8 transition-colors">
      <h3 className="text-2xl font-display font-bold mb-6 text-text-primary tracking-tight">Knowledge Check</h3>

      {progress?.quizCompleted && !submitted && (
        <div className="mb-6 p-4 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300 border border-emerald-500/20 rounded-xl text-sm font-medium">
          You have already passed this quiz with a score of {progress.quizScore}%! You can retake it below.
        </div>
      )}

      <div className="space-y-8">
        {topic.quiz.map((q, qIndex) => (
          <div key={qIndex} className="space-y-4">
            <p className="font-display font-semibold text-base sm:text-lg text-text-primary">
              {qIndex + 1}. {q.question}
            </p>
            <div className="space-y-2.5">
              {q.options.map((opt, oIndex) => {
                let btnClass = "w-full text-left p-4 rounded-xl border text-sm sm:text-base transition-all font-sans ";

                if (!submitted) {
                  btnClass += answers[qIndex] === oIndex
                    ? "border-primary-500 bg-primary-500/10 text-primary-600 dark:text-primary-400 font-medium ring-1 ring-primary-500/30"
                    : "border-border hover:border-primary-500/40 bg-surface-2 text-text-secondary hover:text-text-primary";
                } else {
                  const isCorrectAnswer = results[qIndex].correctOptionIndex === oIndex;
                  const isUserAnswer = answers[qIndex] === oIndex;

                  if (isCorrectAnswer) {
                    btnClass += "border-emerald-500 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 font-medium";
                  } else if (isUserAnswer) {
                    btnClass += "border-rose-500 bg-rose-500/10 text-rose-700 dark:text-rose-300 font-medium";
                  } else {
                    btnClass += "border-border opacity-50 bg-surface-2 text-text-muted";
                  }
                }

                return (
                  <button
                    key={oIndex}
                    disabled={submitted}
                    onClick={() => handleSelectOption(qIndex, oIndex)}
                    className={btnClass}
                  >
                    {opt}
                  </button>
                );
              })}
            </div>

            {submitted && results && (
              <div className={`p-4 rounded-xl mt-3 border ${results[qIndex].isCorrect ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-800 dark:text-emerald-300' : 'bg-rose-500/10 border-rose-500/20 text-rose-800 dark:text-rose-300'}`}>
                <p className="font-semibold text-sm">{results[qIndex].isCorrect ? "Correct!" : "Incorrect"}</p>
                <p className="mt-1 text-xs sm:text-sm text-text-secondary">{results[qIndex].explanation}</p>
              </div>
            )}
          </div>
        ))}
      </div>

      {!submitted ? (
        <button
          onClick={handleSubmit}
          disabled={submitting}
          className="mt-8 w-full bg-primary-600 hover:bg-primary-500 text-white font-semibold py-3.5 px-6 rounded-xl transition-all shadow-sm disabled:opacity-60"
        >
          {submitting ? "Evaluating..." : "Submit Answers"}
        </button>
      ) : (
        <div className="mt-8 text-center p-6 bg-surface-2 border border-border rounded-xl">
          <h4 className="text-2xl font-display font-bold mb-2 text-text-primary">Your Score: {score}%</h4>
          <p className="text-text-secondary text-sm mb-4">
            {score >= 70 ? "Great job! You passed the quiz." : "Keep studying and try again."}
          </p>
          <button
            onClick={() => {
              setSubmitted(false);
              setAnswers(new Array(topic.quiz.length).fill(null));
              setResults(null);
            }}
            className="px-6 py-2.5 border border-primary-500/40 text-primary-600 dark:text-primary-400 font-semibold text-sm rounded-xl hover:bg-primary-500/10 transition-colors"
          >
            Retake Quiz
          </button>
        </div>
      )}
    </div>
  );
}
