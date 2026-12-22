const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

async function main() {
  const calls = [];
  const auth = {
    getSession: async () => ({ data: { session: { access_token: "session-token", user: { id: "user-id" } } }, error: null }),
    refreshSession: async () => ({ data: { session: { access_token: "refreshed-token" } }, error: null }),
    signInWithPassword: async value => { calls.push(["signInWithPassword", value]); return { data: { session: {} }, error: null }; },
    signUp: async value => { calls.push(["signUp", value]); return { data: { user: {}, session: null }, error: null }; },
    signInWithOAuth: async value => { calls.push(["signInWithOAuth", value]); return { data: {}, error: null }; },
    signOut: async value => { calls.push(["signOut", value]); return { error: null }; },
    resetPasswordForEmail: async (...value) => { calls.push(["resetPasswordForEmail", ...value]); return { error: null }; },
    resend: async value => { calls.push(["resend", value]); return { error: null }; },
    verifyOtp: async value => { calls.push(["verifyOtp", value]); return { data: { session: {} }, error: null }; },
    updateUser: async value => { calls.push(["updateUser", value]); return { data: { user: { id: "user-id" } }, error: null }; },
    onAuthStateChange: callback => ({ data: { subscription: { unsubscribe() {} } } })
  };
  const client = { auth, storage: { from: () => ({}) } };
  const window = {
    location: { hostname: "musicfinder-web.vercel.app", origin: "https://musicfinder-web.vercel.app", pathname: "/admin.html" },
    supabase: { createClient: (...args) => { calls.push(["createClient", ...args]); return client; } }
  };
  const fetched = [];
  const context = vm.createContext({
    window,
    fetch: async (url, options) => {
      fetched.push([url, options]);
      return { ok: true, json: async () => url.endsWith("/auth/v1/settings")
        ? ({ external: { email: true, google: true } })
        : ({ url: "https://project.supabase.co", publishableKey: "public-key" }) };
    },
    URL: global.URL
  });
  const source = fs.readFileSync(path.join(__dirname, "..", "frontend", "auth-client.js"), "utf8");
  vm.runInContext(source, context, { filename: "auth-client.js" });
  const api = window.MFAuth;
  assert.ok(api, "MFAuth is exposed");
  await api.init();
  await api.init();
  assert.equal(calls.filter(call => call[0] === "createClient").length, 1, "client initializes once");
  assert.equal(api.isGoogleEnabled(), true, "object-shaped Supabase provider settings are supported");
  assert.equal(await api.getSession().then(session => session.access_token), "session-token");
  assert.equal(await api.refreshSession().then(session => session.access_token), "refreshed-token");
  await api.signIn(" Person@Example.com ", "password123");
  await api.signUp(" Person@Example.com ", "password123");
  await api.signInWithGoogle();
  await api.resetPassword(" Person@Example.com ");
  await api.resendSignup(" Person@Example.com ");
  await api.verifyOtp(" confirmation-hash ", "email");
  await api.updatePassword("new-password123");
  await api.updateName("New Name");
  await api.signOut();
  assert.equal(calls.find(call => call[0] === "signInWithPassword")[1].email, "person@example.com");
  assert.equal(calls.find(call => call[0] === "signUp")[1].email, "person@example.com");
  assert.equal(calls.find(call => call[0] === "signInWithOAuth")[1].provider, "google");
  assert.equal(calls.find(call => call[0] === "signInWithOAuth")[1].options.redirectTo, "https://musicfinder-web.vercel.app/admin.html");
  assert.equal(calls.find(call => call[0] === "resetPasswordForEmail")[1], "person@example.com");
  assert.equal(calls.find(call => call[0] === "resend")[1].email, "person@example.com");
  assert.equal(calls.find(call => call[0] === "resend")[1].options.emailRedirectTo, "https://musicfinder-web.vercel.app/?auth=confirmed");
  const verified = calls.find(call => call[0] === "verifyOtp")[1];
  assert.equal(verified.token_hash, "confirmation-hash");
  assert.equal(verified.type, "email");
  assert.equal(calls.find(call => call[0] === "signOut")[1].scope, "local");
  assert.ok(fetched.some(([url]) => url.endsWith("/config/supabase")));
  console.log("AUTH CLIENT TESTS: PASS (singleton, provider settings, normalized email, session, OAuth, recovery, confirmation)");
}

main().catch(error => { console.error(error); process.exitCode = 1; });
