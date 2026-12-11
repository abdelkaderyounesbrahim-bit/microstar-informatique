"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError } from "@/lib/api";
import { useLocale } from "@/providers/locale-provider";
import { Icon } from "@/components/ui/icon";
import { LanguagePicker } from "@/components/layout/language-picker";

type LoginOptions = { mfa_enabled: boolean };

export default function AdminLogin() {
  const { tKey } = useLocale();
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [mfaProof, setMfaProof] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [mfaEnabled, setMfaEnabled] = useState<boolean | null>(null);
  const [optionsError, setOptionsError] = useState(false);

  useEffect(() => {
    let active = true;
    api<LoginOptions>("/admin/login-options")
      .then((result) => {
        if (active) setMfaEnabled(Boolean(result.mfa_enabled));
      })
      .catch(() => {
        if (active) setOptionsError(true);
      });
    return () => { active = false; };
  }, []);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy || mfaEnabled === null) return;
    setBusy(true);
    setError("");
    try {
      const cleanedProof = mfaProof.replace(/[\s-]/g, "");
      const isTotp = /^\d{6}$/.test(cleanedProof);
      await api("/admin/login", {
        method: "POST",
        body: JSON.stringify({
          username: username.trim(),
          password,
          ...(mfaEnabled && mfaProof ? (isTotp ? { totp_code: cleanedProof } : { recovery_code: mfaProof }) : {}),
        }),
      });
      router.replace("/admin");
    } catch (cause) {
      if (cause instanceof ApiError && cause.detail === "mfa_code_required") {
        setMfaEnabled(true);
        setError(tKey("admin.login.enter_your_authenticator_code"));
      } else if (cause instanceof ApiError && cause.detail === "admin_mfa_not_configured") {
        setError(tKey("admin.login.mfa_not_configured"));
      } else {
        setError(cause instanceof ApiError
          ? tKey("admin.login.the_username_or_password_is")
          : tKey("admin.login.could_not_connect_to_the"));
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="admin-login-page">
      <div className="admin-login-card">
        <div className="admin-login-head">
          <Link href="/" aria-label={tKey("store.order.detail.back_to_store")}>
            <Image src="/logo.svg" alt="MICROSTAR" width={270} height={78} priority />
          </Link>
          <LanguagePicker />
        </div>
        <div className="admin-login-title-icon"><Icon name="lock" size={22} /></div>
        <h1>{tKey("admin.login.admin_sign_in")}</h1>
        <p>{tKey("admin.login.this_page_is_for_microstar")}</p>

        {optionsError && <div className="notice notice-error" role="alert">{tKey("admin.login.could_not_load_login_security_options")}</div>}
        {mfaEnabled === null && !optionsError && <div className="admin-login-mfa-loading">{tKey("admin.login.loading_login_security_options")}</div>}
        {error && <div className="notice notice-error" role="alert">{error}</div>}

        <form onSubmit={submit} className="admin-login-form">
          <label className="label" htmlFor="admin-username">{tKey("admin.login.username")}</label>
          <input
            id="admin-username"
            className="field"
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            required
            placeholder={tKey("admin.login.enter_your_username")}
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
          <label className="label" htmlFor="admin-password">{tKey("admin.login.password")}</label>
          <input
            id="admin-password"
            className="field"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          {mfaEnabled && <>
            <label className="label" htmlFor="admin-mfa-proof">{tKey("admin.login.authenticator_or_recovery_code")}</label>
            <input
              id="admin-mfa-proof"
              className="field"
              type="text"
              inputMode="text"
              autoComplete="one-time-code"
              maxLength={39}
              placeholder={tKey("admin.login.authenticator_or_recovery_placeholder")}
              required
              value={mfaProof}
              onChange={(event) => setMfaProof(event.target.value.toUpperCase().replace(/[^A-F0-9-]/g, "").slice(0, 39))}
            />
            <small className="admin-login-mfa-help">{tKey("admin.login.recovery_code_help")}</small>
          </>}
          <button className="btn btn-teal w-full" disabled={busy || mfaEnabled === null || optionsError} type="submit">
            {busy ? tKey("admin.login.checking") : tKey("admin.login.open_the_admin_dashboard")}
          </button>
        </form>
        <Link href="/" className="admin-login-back"><Icon name="arrow" size={15} /> {tKey("store.order.detail.back_to_store")}</Link>
        <small>MICROSTAR INFORMATIQUE · TIARET</small>
      </div>
    </main>
  );
}
