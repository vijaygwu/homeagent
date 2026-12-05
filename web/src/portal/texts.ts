// The two texts every signed-in page of the portal shows in the place of
// what it reads: one while a reading is on its way, one where it failed.
// The owner's home, the page of where the assessments go and the app
// itself, while it asks who is signed in, take them from here.

export const LOADING = "Loading…";
export const FAILED = "Could not load. Reload the page to try again.";

// What the header says, in one line under its bar, where a sign-out was
// not answered as carried out: the page cannot know whether the session
// was ended, and says so.
export const SIGN_OUT_FAILED =
  "Could not sign out. You may still be signed in. Try again.";
