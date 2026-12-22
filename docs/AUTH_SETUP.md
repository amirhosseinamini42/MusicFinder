# MusicFinder email authentication setup

The shared Login Panel uses Supabase Auth. The frontend changes alone cannot
change the hosted project's email-confirmation policy or email templates.

## First-time account creation

In the Supabase Dashboard, open **Authentication → Sign In / Providers → Email**
and turn **Confirm email** off. With confirmation disabled, `signUp(email,
password)` should return an authenticated session immediately. The Login Panel
intentionally asks only for email and password; it does not request a signup
code or send a signup-verification email.

The API verifies Supabase sessions and still requires Supabase to report a
confirmed email. Supabase marks email identities as confirmed when the
confirmation requirement is disabled. Do not remove that server-side check.

## Password recovery by email code

In **Authentication → Email Templates → Reset Password**, use the OTP token
placeholder `{{ .Token }}` in the message body and tell the user to enter that
code in the Login Panel. Do not use `{{ .ConfirmationURL }}` for this template
if the desired experience is a manually entered code.

The Login Panel requests a recovery message with `resetPasswordForEmail`, then
verifies the submitted code using `verifyOtp({ email, token, type: "recovery" })`
before calling `updateUser({ password })`. A code that is invalid or expired
cannot reach the password-update step.

Also allow `https://musicfinder-web.vercel.app/?auth=recovery` in the project's
Supabase **Authentication → URL Configuration → Redirect URLs** list.

## Required verification

After changing the hosted settings, test with a new email address:

1. Create an account using only email and password. It should sign in without
   asking for a signup code.
2. Sign out and use **Forgot password?**.
3. Confirm the Reset Password email contains a one-time code.
4. Submit the code and a new password. Try an incorrect/expired code as well;
   the password must not change.

These settings are hosted in Supabase and are not changed by editing this
repository. No production configuration or deployment is performed by the
local code changes.
