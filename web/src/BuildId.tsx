import { Button } from "@base-ui/react/button";
import { useState } from "react";

export function BuildId({ id }: { id: number }) {
  const [message, setMessage] = useState("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(String(id));
      setMessage("Copied");
    } catch {
      setMessage("Select the ID to copy it manually.");
    }
  }
  return (
    <div className="buildId">
      Build ID <strong>{id}</strong>
      <Button onClick={copy} aria-label={`Copy Build ID ${id}`}>
        Copy ID
      </Button>
      <span role="status">{message}</span>
    </div>
  );
}
