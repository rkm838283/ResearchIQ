import { useState } from "react";
import { supabase } from "../services/supabase";

export default function AuthScreen({ notice = "" }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [codeSent, setCodeSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      if (mode === "signup") {
        const { data, error: authError } = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: { emailRedirectTo: window.location.origin },
        });
        if (authError) throw authError;
        if (!data.session) {
          setMessage("Check your email to confirm your account, then return here to sign in.");
        }
      } else if (mode === "code") {
        if (!codeSent) {
          const { error: authError } = await supabase.auth.signInWithOtp({
            email: email.trim(),
            options: { shouldCreateUser: false },
          });
          if (authError) throw authError;
          setCodeSent(true);
          setMessage("A sign-in code has been sent to your email.");
        } else {
          const { error: authError } = await supabase.auth.verifyOtp({
            email: email.trim(),
            token: code.trim(),
            type: "email",
          });
          if (authError) throw authError;
        }
      } else {
        const { error: authError } = await supabase.auth.signInWithPassword({
          email: email.trim(),
          password,
        });
        if (authError) throw authError;
      }
    } catch (authError) {
      setError(authError.message || "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={submit}>
        <div className="brand-mark">R</div>
        <span className="eyebrow">RESEARCHIQ</span>
        <h1>{mode === "signup" ? "Create your account" : "Welcome back"}</h1>
        <p>
          Sign in with your Supabase account to access your private research library and chats.
        </p>
        {notice && <p className="auth-message" role="status">{notice}</p>}
        <div className="auth-modes">
          <button type="button" className={mode === "login" ? "active" : ""} onClick={() => changeMode("login")}>Password</button>
          <button type="button" className={mode === "code" ? "active" : ""} onClick={() => changeMode("code")}>Email code</button>
          <button type="button" className={mode === "signup" ? "active" : ""} onClick={() => changeMode("signup")}>Sign up</button>
        </div>
        <label>
          Email
          <input
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
        </label>
        {mode !== "code" && <label>
          Password
          <input
            type="password"
            autoComplete={mode === "signup" ? "new-password" : "current-password"}
            minLength={8}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </label>}
        {mode === "code" && codeSent && <label>
          Email sign-in code
          <input
            inputMode="numeric"
            autoComplete="one-time-code"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            required
          />
        </label>}
        {error && <p className="auth-error" role="alert">{error}</p>}
        {message && <p className="auth-message" role="status">{message}</p>}
        <button className="primary-btn" type="submit" disabled={busy}>
          {busy ? "Please wait..." : mode === "signup"
            ? "Create account"
            : mode === "code"
              ? codeSent ? "Verify code" : "Send sign-in code"
              : "Log in"}
        </button>
      </form>
    </main>
  );

  function changeMode(nextMode) {
    setMode(nextMode);
    setPassword("");
    setCode("");
    setCodeSent(false);
    setError("");
    setMessage("");
  }
}
