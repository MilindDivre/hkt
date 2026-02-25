import React from "react";

export default function CheckpointCard({ checkpoint }) {
  if (!checkpoint) {
    return <div className="checkpoint muted">No checkpoint yet.</div>;
  }

  return (
    <div className="checkpoint fade-in">
      <h3>Checkpoint</h3>
      <p><strong>agent_say:</strong> {checkpoint.agent_say}</p>
      <p><strong>next_question:</strong> {checkpoint.next_question}</p>
      <p><strong>actions:</strong> {(checkpoint.actions || []).join(" | ")}</p>
      <p><strong>compliance_note:</strong> {checkpoint.compliance_note}</p>
      <p><strong>citations:</strong> {(checkpoint.citations || []).join(", ")}</p>
    </div>
  );
}