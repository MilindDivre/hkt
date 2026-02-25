import React from "react";
import CheckpointCard from "./CheckpointCard";

export default function SuggestionPanel({ streamText, checkpoint }) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h2>Suggested Reply</h2>
      </div>
      <div className="stream-box">{streamText || "Waiting for final transcript..."}</div>
      <CheckpointCard checkpoint={checkpoint} />
    </section>
  );
}