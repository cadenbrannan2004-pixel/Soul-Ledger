import { Button } from "@base-ui/react/button";
import { useEffect, useState } from "react";

export function BuildId({ id }: { id: number }) {
  return <CopyId key={id} id={id} />;
}

function CopyId({ id }: { id: number }) {
  const [notice, setNotice] = useState<{ message: string }>();
  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(undefined), 2500);
    return () => clearTimeout(timer);
  }, [notice]);
  async function copy() {
    try {
      await navigator.clipboard.writeText(String(id));
      setNotice({ message: "Copied" });
    } catch {
      setNotice({ message: "Select the ID to copy it manually." });
    }
  }
  return (
    <div className="buildId">
      Build ID <strong>{id}</strong>
      <Button onClick={copy} aria-label={`Copy Build ID ${id}`}>
        Copy ID
      </Button>
      <span role="status">{notice?.message}</span>
    </div>
  );
}
