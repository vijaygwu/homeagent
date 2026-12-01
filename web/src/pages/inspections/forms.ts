// The keyboard's place of a form that stands behind a button (look rule
// 14), for every form of the Inspections page: in the form's first field
// when the form opens, and on the button that opened it when it closes, on
// Cancel and once its command was carried out.
import { type RefObject, useEffect, useRef } from "react";

/**
 * The two elements a form behind a button is told by, and the moving of
 * the keyboard's place between them as `open` changes. The view gives
 * `form` to its `form` element, which it draws only while the form is
 * open, and `opener` to the button that opens it, which it draws only
 * while the form is closed:
 *
 *     const [open, setOpen] = useState(false);
 *     const { form, opener } = useKeyboardPlace(open);
 *
 * Nothing is moved when the view is first drawn, whichever way it is.
 */
export function useKeyboardPlace(open: boolean): {
  form: RefObject<HTMLFormElement | null>;
  opener: RefObject<HTMLButtonElement | null>;
} {
  const form = useRef<HTMLFormElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(open);
  useEffect(() => {
    if (open && !wasOpen.current) {
      form.current
        ?.querySelector<HTMLElement>("input, select, textarea")
        ?.focus();
    } else if (!open && wasOpen.current) {
      opener.current?.focus();
    }
    wasOpen.current = open;
  }, [open]);
  return { form, opener };
}
