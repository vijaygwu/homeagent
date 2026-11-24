import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { ADMIN, json, renderAt, stubFetch } from "../test/helpers";
import { SignIn } from "./SignIn";

async function submit(email: string, password: string) {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email"), email);
  await user.type(screen.getByLabelText("Password"), password);
  await user.click(screen.getByRole("button", { name: "Sign in" }));
}

// A 401 from login tells the user the credentials are wrong.
test("shows the wrong-credentials message on 401", async () => {
  stubFetch({
    "POST /api/auth/login": () => json(401, { error: "invalid_credentials" }),
  });
  const onSignedIn = vi.fn();
  renderAt("/signin", <SignIn onSignedIn={onSignedIn} />);

  await submit(ADMIN.email, "wrong-password");

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Email or password is wrong");
  expect(onSignedIn).not.toHaveBeenCalled();
});

// A 403 `locked` from login tells the user to wait out the lockout.
test("shows the lockout message on 403 locked", async () => {
  stubFetch({ "POST /api/auth/login": () => json(403, { error: "locked" }) });
  const onSignedIn = vi.fn();
  renderAt("/signin", <SignIn onSignedIn={onSignedIn} />);

  await submit(ADMIN.email, "any-password");

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Too many attempts. Try again in 15 minutes.");
  expect(onSignedIn).not.toHaveBeenCalled();
});

// A 403 that is not a lockout (a failed CSRF check) is not called a lockout.
test("does not show the lockout message for a 403 csrf_failed", async () => {
  stubFetch({
    "POST /api/auth/login": () => json(403, { error: "csrf_failed" }),
  });
  renderAt("/signin", <SignIn onSignedIn={vi.fn()} />);

  await submit(ADMIN.email, "any-password");

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "Sign-in failed. Reload the page and try again.",
  );
});

// A 200 hands the signed-in user to the caller and sends what was typed.
test("posts the typed email and password and reports the signed-in user", async () => {
  const { calls } = stubFetch({
    "POST /api/auth/login": () => json(200, ADMIN),
  });
  const onSignedIn = vi.fn();
  renderAt("/signin", <SignIn onSignedIn={onSignedIn} />);

  await submit(ADMIN.email, "the-right-password");

  await vi.waitFor(() => expect(onSignedIn).toHaveBeenCalledWith(ADMIN));
  expect(await calls[0]?.json()).toEqual({
    email: ADMIN.email,
    password: "the-right-password",
  });
  expect(screen.queryByRole("alert")).toBeNull();
});
