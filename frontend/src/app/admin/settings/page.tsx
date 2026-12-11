"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AdminPageTitle, AdminPanel, LoadingState } from "@/components/admin/admin-primitives";
import { Icon } from "@/components/ui/icon";
import { api, ApiError } from "@/lib/api";
import { useLocale } from "@/providers/locale-provider";

type MfaEnrollment = { qr_data_url: string; manual_secret: string; expires_in_seconds: number };
type SecuritySettings = {
  mfa_enabled: boolean;
  mfa_locked: boolean;
  totp_enrolled: boolean;
  recovery_codes_remaining: number;
  updated_at: string | null;
};
type EnrollmentConfirmed = SecuritySettings & { recovery_codes: string[] };

export default function AdminSettingsPage() {
  const { tKey } = useLocale();
  const [settings, setSettings] = useState<SecuritySettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [enrollment, setEnrollment] = useState<MfaEnrollment | null>(null);
  const [enrollmentPassword, setEnrollmentPassword] = useState("");
  const [enrollmentCode, setEnrollmentCode] = useState("");
  const [enrollmentBusy, setEnrollmentBusy] = useState(false);
  const [disablePassword, setDisablePassword] = useState("");
  const [disableProof, setDisableProof] = useState("");
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    try {
      const result = await api<SecuritySettings>("/admin/security-settings", { signal });
      setSettings(result);
      setError("");
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === "AbortError")) {
        setError(tKey("admin.settings.load_failed"));
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [tKey]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  const startEnrollment = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (enrollmentBusy || !settings || settings.mfa_enabled) return;
    setEnrollmentBusy(true);
    setError("");
    setSuccess("");
    try {
      const result = await api<MfaEnrollment>("/admin/security-settings/mfa/enrollment/start", {
        method: "POST",
        body: JSON.stringify({ current_password: enrollmentPassword }),
      });
      setEnrollment(result);
      setEnrollmentCode("");
      setEnrollmentPassword("");
    } catch (cause) {
      const detail = cause instanceof ApiError && typeof cause.detail === "string" ? cause.detail : "";
      setError(detail === "invalid_credentials" ? tKey("admin.settings.invalid_password_or_code") : tKey("admin.settings.enrollment_start_failed"));
    } finally {
      setEnrollmentBusy(false);
    }
  };

  const confirmEnrollment = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (enrollmentBusy || !enrollment) return;
    setEnrollmentBusy(true);
    setError("");
    try {
      const updated = await api<EnrollmentConfirmed>("/admin/security-settings/mfa/enrollment/confirm", {
        method: "POST",
        body: JSON.stringify({ totp_code: enrollmentCode }),
      });
      const { recovery_codes: issuedCodes, ...securitySettings } = updated;
      setSettings(securitySettings);
      setRecoveryCodes(issuedCodes);
      setEnrollment(null);
      setEnrollmentCode("");
      setSuccess(tKey("admin.mfa_enrollment.setup_success"));
    } catch (cause) {
      const detail = cause instanceof ApiError && typeof cause.detail === "string" ? cause.detail : "";
      if (detail === "admin_mfa_enrollment_expired") {
        setEnrollment(null);
        setEnrollmentCode("");
        setError(tKey("admin.mfa_enrollment.expired"));
      } else {
        setError(tKey("admin.mfa_enrollment.invalid_code"));
      }
    } finally {
      setEnrollmentBusy(false);
    }
  };

  const disableMfa = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!settings?.mfa_enabled || saving) return;
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const cleaned = disableProof.replace(/[\s-]/g, "");
      const isTotp = /^\d{6}$/.test(cleaned);
      const updated = await api<SecuritySettings>("/admin/security-settings/mfa", {
        method: "PUT",
        body: JSON.stringify({
          enabled: false,
          current_password: disablePassword,
          ...(isTotp ? { totp_code: cleaned } : { recovery_code: disableProof }),
        }),
      });
      setSettings(updated);
      setDisablePassword("");
      setDisableProof("");
      setSuccess(tKey("admin.settings.mfa_disabled_success"));
    } catch (cause) {
      if (cause instanceof ApiError) {
        const detail = typeof cause.detail === "string" ? cause.detail : "";
        const messages: Record<string, string> = {
          invalid_credentials: tKey("admin.settings.invalid_password_or_code"),
          mfa_code_required: tKey("admin.settings.enter_authenticator_code"),
          admin_mfa_locked_by_server: tKey("admin.settings.mfa_locked_by_server"),
          admin_mfa_configuration_error: tKey("admin.settings.mfa_configuration_error"),
        };
        setError(messages[detail] || tKey("admin.settings.update_failed"));
      } else {
        setError(tKey("admin.settings.update_failed"));
      }
    } finally {
      setSaving(false);
    }
  };

  const downloadRecoveryCodes = () => {
    if (!recoveryCodes?.length) return;
    const content = [
      "MICROSTAR INFORMATIQUE — ADMINISTRATOR MFA RECOVERY CODES",
      "Keep these codes offline in a secure place. Each code can be used once.",
      "Do not share this file. These codes are shown only once.",
      "",
      ...recoveryCodes.map((code, index) => `${String(index + 1).padStart(2, "0")}. ${code}`),
      "",
    ].join("\n");
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "microstar-admin-mfa-recovery-codes.txt";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const copyRecoveryCodes = async () => {
    if (!recoveryCodes?.length || !navigator.clipboard) return;
    try {
      await navigator.clipboard.writeText(recoveryCodes.join("\n"));
      setSuccess(tKey("admin.settings.recovery_codes_copied"));
    } catch {
      setError(tKey("admin.settings.recovery_codes_copy_failed"));
    }
  };

  if (loading) return <LoadingState />;

  return <>
    <AdminPageTitle title={tKey("admin.settings.title")} subtitle={tKey("admin.settings.subtitle")} />
    {error && <div className="notice notice-error" role="alert">{error}</div>}
    {success && <div className="notice notice-success" role="status">{success}</div>}
    <div className="admin-settings-grid">
      <AdminPanel title={tKey("admin.settings.security_title")}>
        {!settings ? <div className="admin-empty">{tKey("admin.settings.no_settings")}</div> : <>
          <div className={`admin-mfa-status ${settings.mfa_enabled ? "is-enabled" : "is-disabled"}`}>
            <span className="admin-mfa-status-icon"><Icon name={settings.mfa_enabled ? "lock" : "eyeOff"} size={23} /></span>
            <div>
              <strong>{settings.mfa_enabled ? tKey("admin.settings.mfa_status_enabled") : tKey("admin.settings.mfa_status_disabled")}</strong>
              <p>{settings.mfa_enabled ? tKey("admin.settings.mfa_status_enabled_help") : tKey("admin.settings.mfa_status_disabled_help")}</p>
            </div>
            <span className="admin-mfa-status-pill">{settings.mfa_enabled ? tKey("admin.settings.on") : tKey("admin.settings.off")}</span>
          </div>
          <div className="admin-mfa-facts">
            <div><small>{tKey("admin.settings.your_authenticator")}</small><strong>{settings.totp_enrolled ? tKey("admin.settings.enrolled") : tKey("admin.settings.not_enrolled")}</strong></div>
            <div><small>{tKey("admin.settings.recovery_codes_remaining")}</small><strong>{settings.recovery_codes_remaining}</strong></div>
          </div>
          {settings.mfa_locked && <div className="notice notice-info">{tKey("admin.settings.mfa_locked_by_environment")}</div>}

          {recoveryCodes && <section className="admin-mfa-recovery-panel" aria-labelledby="mfa-recovery-title">
            <div className="admin-mfa-recovery-heading"><Icon name="lock" size={22} /><div>
              <h3 id="mfa-recovery-title">{tKey("admin.settings.recovery_codes_title")}</h3>
              <p>{tKey("admin.settings.recovery_codes_description")}</p>
            </div></div>
            <ol className="admin-mfa-recovery-list">
              {recoveryCodes.map((code, index) => <li key={code}><span>{String(index + 1).padStart(2, "0")}</span><code>{code}</code></li>)}
            </ol>
            <div className="admin-mfa-recovery-actions">
              <button type="button" className="btn btn-teal" onClick={downloadRecoveryCodes}><Icon name="download" size={16} />{tKey("admin.settings.download_recovery_codes")}</button>
              <button type="button" className="btn btn-outline" onClick={() => void copyRecoveryCodes()}><Icon name="receipt" size={16} />{tKey("admin.settings.copy_recovery_codes")}</button>
            </div>
            <button type="button" className="admin-mfa-recovery-dismiss" onClick={() => setRecoveryCodes(null)}>{tKey("admin.settings.recovery_codes_saved")}</button>
          </section>}

          {!settings.mfa_enabled && <section className="admin-mfa-enrollment-panel">
            {!enrollment ? <form onSubmit={startEnrollment}>
              <div><strong>{tKey("admin.mfa_enrollment.title")}</strong><p>{tKey("admin.mfa_enrollment.setup_from_dashboard")}</p></div>
              <label className="label" htmlFor="mfa-enroll-password">{tKey("admin.settings.confirm_current_password")}</label>
              <input id="mfa-enroll-password" className="field" type="password" autoComplete="current-password" required minLength={12} maxLength={256} value={enrollmentPassword} onChange={(event) => setEnrollmentPassword(event.target.value)} />
              <button className="btn btn-teal admin-mfa-action" type="submit" disabled={enrollmentBusy}>{enrollmentBusy ? tKey("admin.settings.saving") : tKey("admin.settings.enable_mfa")}</button>
            </form> : <div className="admin-mfa-enrollment-content">
              <p>{tKey("admin.mfa_enrollment.scan_qr_description")}</p>
              <img className="admin-mfa-enrollment-qr" src={enrollment.qr_data_url} alt={tKey("admin.mfa_enrollment.qr_alt")} />
              <div className="admin-mfa-manual-key"><small>{tKey("admin.mfa_enrollment.manual_key")}</small><code>{enrollment.manual_secret}</code></div>
              <form onSubmit={confirmEnrollment}>
                <label className="label" htmlFor="mfa-enroll-confirm-code">{tKey("admin.mfa_enrollment.confirm_code")}</label>
                <input id="mfa-enroll-confirm-code" className="field" type="text" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required value={enrollmentCode} onChange={(event) => setEnrollmentCode(event.target.value.replace(/\D/g, "").slice(0, 6))} />
                <button className="btn btn-teal admin-mfa-action" type="submit" disabled={enrollmentBusy || enrollmentCode.length !== 6}>{enrollmentBusy ? tKey("admin.settings.saving") : tKey("admin.mfa_enrollment.confirm_and_continue")}</button>
              </form>
              <small>{tKey("admin.mfa_enrollment.expires_in_ten_minutes")}</small>
            </div>}
          </section>}

          {settings.mfa_enabled && <form className="admin-mfa-change-form" onSubmit={disableMfa}>
            <p className="admin-mfa-disable-help">{tKey("admin.settings.disable_mfa_help")}</p>
            <div>
              <label className="label" htmlFor="mfa-current-password">{tKey("admin.settings.confirm_current_password")}</label>
              <input id="mfa-current-password" className="field" type="password" autoComplete="current-password" required value={disablePassword} onChange={(event) => setDisablePassword(event.target.value)} />
            </div>
            {!settings.mfa_locked && <>
              <div>
                <label className="label" htmlFor="mfa-current-code">{tKey("admin.login.authenticator_or_recovery_code")}</label>
                <input id="mfa-current-code" className="field" type="text" inputMode="text" autoComplete="one-time-code" maxLength={39} required value={disableProof} onChange={(event) => setDisableProof(event.target.value.toUpperCase().replace(/[^A-F0-9-]/g, "").slice(0, 39))} />
              </div>
              <button type="submit" className="btn btn-outline admin-mfa-action" disabled={saving}>
                <Icon name="lock" size={16} />{saving ? tKey("admin.settings.saving") : tKey("admin.settings.disable_mfa")}
              </button>
            </>}
          </form>}
        </>}
      </AdminPanel>
      <AdminPanel title={tKey("admin.settings.login_behavior_title")}>
        <div className="admin-settings-info-row"><Icon name="lock" size={18} /><p>{tKey("admin.settings.login_behavior_description")}</p></div>
        <div className="admin-settings-info-row"><Icon name="phone" size={18} /><p>{tKey("admin.settings.login_field_behavior")}</p></div>
        <div className="admin-settings-info-row"><Icon name="clock" size={18} /><p>{tKey("admin.settings.session_security_behavior")}</p></div>
      </AdminPanel>
    </div>
  </>;
}
