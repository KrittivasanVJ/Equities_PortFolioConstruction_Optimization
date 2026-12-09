/** "Show the code": opens the code window for one step of the analysis. */
import { useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { CodeTopic } from "../api/types";
import { Button } from "../components/Button";
import { CodeWindow } from "./CodeWindow";

interface CodeButtonProps {
  topic: CodeTopic;
  label?: string;
}

export function CodeButton({ topic, label = "Show the code" }: CodeButtonProps) {
  const [open, setOpen] = useState(false);
  const opener = useRef<HTMLElement | null>(null);

  const close = () => {
    setOpen(false);
    opener.current?.focus(); // back to the button that opened the window
  };

  return (
    <>
      <Button
        size="sm"
        icon="code"
        onClick={(event) => {
          opener.current = event.currentTarget;
          setOpen(true);
        }}
      >
        {label}
      </Button>
      {open && createPortal(<CodeWindow topic={topic} onClose={close} />, document.body)}
    </>
  );
}
