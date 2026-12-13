import { useEffect, useRef, type MouseEvent, type ReactNode } from "react";

interface Props {
  label: string;
  onClose: () => void;
  children: ReactNode;
}

export default function Dialog({ label, onClose, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (!ref.current!.open) {
      ref.current!.showModal();
    }
  }, []);

  // The backdrop belongs to the dialog element, the content is inside a div
  function handleClick(e: MouseEvent) {
    if (e.target === ref.current) {
      onClose();
    }
  }

  return (
    <dialog ref={ref} aria-label={label} onClose={onClose} onClick={handleClick}>
      <div className="dialog-content">{children}</div>
    </dialog>
  );
}
