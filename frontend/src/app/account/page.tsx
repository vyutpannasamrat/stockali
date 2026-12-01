"use client";

import React, { useEffect, useState } from "react";
import { Bell, CheckCircle2, MapPin, Shield, User } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { ErrorBanner } from "@/components/ui/FeedbackStates";
import { LANGUAGE_OPTIONS, SupportedLang, useI18n } from "@/lib/i18n";
import {
  deleteCustomerAccount,
  getCustomerNotifications,
  getCustomerProfile,
  markAllNotificationsRead,
  markNotificationRead,
  updateCustomerProfile,
  verifyCustomerContact,
} from "@/lib/api";

export default function AccountPage() {
  const { setLang, t } = useI18n();
  const [profile, setProfile] = useState<any>(null);
  const [notifs, setNotifs] = useState<any[]>([]);
  const [otpTarget, setOtpTarget] = useState("");
  const [otpChannel, setOtpChannel] = useState<"email" | "phone">("email");
  const [locLabel, setLocLabel] = useState("Home");
  const [locAddress, setLocAddress] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      const [p, n] = await Promise.all([getCustomerProfile(), getCustomerNotifications()]);
      setProfile(p);
      setNotifs(n);
      setOtpTarget(p.email || "");
    } catch {
      setError("Please sign in on /login to view your account, saved locations, and notifications.");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSaveProfile() {
    if (!profile) return;
    await updateCustomerProfile({
      preferred_language: profile.preferred_language,
      search_radius_km: Number(profile.search_radius_km),
      notification_prefs: profile.notification_prefs,
      privacy_settings: profile.privacy_settings,
    });
    setStatusMsg("Profile, radius & privacy preferences saved.");
  }

  async function handleDemoVerify() {
    const res = await verifyCustomerContact({
      channel: otpChannel,
      target: otpTarget || "customer@stockali.demo",
      demo_otp: "123456",
    });
    setStatusMsg(`[${res.mode}] Verified ${res.channel}: ${res.note}`);
    await load();
  }

  return (
    <AppShell
      title={t("account.title")}
      subtitle={t("account.subtitle")}
    >
      {error && (
        <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm">{error}</div>
      )}
      {statusMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium">
          {statusMsg}
        </div>
      )}

      {profile && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* Profile & Preferences */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <User className="w-4 h-4 text-blue-600" /> Profile & Discovery Preferences
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <label htmlFor="pref-language" className="text-slate-600 font-semibold">Language</label>
                <select
                  id="pref-language"
                  value={profile.preferred_language}
                  onChange={(e) => {
                    const nextLang = e.target.value as SupportedLang;
                    setProfile({ ...profile, preferred_language: nextLang });
                    setLang(nextLang);
                  }}
                  className="mt-1 w-full min-h-[44px] border border-slate-300 rounded-lg px-3 py-2 text-sm bg-white"
                >
                  {LANGUAGE_OPTIONS.map((opt) => (
                    <option key={opt.code} value={opt.code}>
                      {opt.label} ({opt.nativeLabel})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="pref-radius" className="text-slate-600 font-semibold">Search Radius (2–25 km)</label>
                <input
                  id="pref-radius"
                  type="number"
                  min={2}
                  max={25}
                  value={profile.search_radius_km}
                  onChange={(e) => setProfile({ ...profile, search_radius_km: e.target.value })}
                  className="mt-1 w-full border border-slate-200 rounded-lg px-2.5 py-1.5"
                />
              </div>
            </div>

            <div className="space-y-2 text-xs">
              <div className="font-semibold text-slate-700 flex items-center gap-1.5">
                <Shield className="w-3.5 h-3.5 text-emerald-600" /> Privacy & Notification Controls
              </div>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={!!profile.notification_prefs?.restock_alerts}
                  onChange={(e) =>
                    setProfile({
                      ...profile,
                      notification_prefs: { ...profile.notification_prefs, restock_alerts: e.target.checked },
                    })
                  }
                />
                Receive restock & nearby alternative alerts
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={!!profile.privacy_settings?.share_approximate_location}
                  onChange={(e) =>
                    setProfile({
                      ...profile,
                      privacy_settings: { ...profile.privacy_settings, share_approximate_location: e.target.checked },
                    })
                  }
                />
                Use approximate location only (privacy-preserving PostGIS distance)
              </label>
            </div>

            <button
              onClick={handleSaveProfile}
              className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
            >
              Save Preferences
            </button>

            {/* Demo Contact Verification */}
            <div className="pt-3 border-t border-slate-100 space-y-2">
              <div className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-blue-600" />
                Contact Verification [DEMONSTRATION OTP: 123456]
              </div>
              <div className="flex flex-wrap gap-2 text-xs">
                <select
                  value={otpChannel}
                  onChange={(e) => setOtpChannel(e.target.value as "email" | "phone")}
                  className="border border-slate-200 rounded-lg px-2 py-1.5"
                >
                  <option value="email">Email ({profile.email_verified ? "Verified" : "Unverified"})</option>
                  <option value="phone">Phone ({profile.phone_verified ? "Verified" : "Unverified"})</option>
                </select>
                <input
                  type="text"
                  value={otpTarget}
                  onChange={(e) => setOtpTarget(e.target.value)}
                  className="flex-1 border border-slate-200 rounded-lg px-2.5 py-1.5"
                />
                <button
                  onClick={handleDemoVerify}
                  className="px-3 py-1.5 rounded-lg bg-blue-600 text-white font-semibold"
                >
                  Verify (Demo)
                </button>
              </div>
            </div>

            {/* Saved Locations & Account Privacy */}
            <div className="pt-3 border-t border-slate-100 space-y-2 text-xs">
              <div className="font-semibold text-slate-700 flex items-center gap-1.5">
                <MapPin className="w-3.5 h-3.5 text-rose-600" /> Saved Locations
              </div>
              <div className="flex flex-wrap gap-2">
                <select
                  aria-label="Location label"
                  value={locLabel}
                  onChange={(e) => setLocLabel(e.target.value)}
                  className="border border-slate-200 rounded-lg px-2 py-1.5 bg-white"
                >
                  <option value="Home">Home</option>
                  <option value="Work">Work</option>
                  <option value="Other">Other</option>
                </select>
                <input
                  type="text"
                  value={locAddress}
                  onChange={(e) => setLocAddress(e.target.value)}
                  placeholder="Enter neighborhood or address..."
                  className="flex-1 min-w-[160px] border border-slate-200 rounded-lg px-2.5 py-1.5"
                />
                <button
                  type="button"
                  onClick={async () => {
                    if (!locAddress.trim() || !profile) return;
                    const updated = [...(profile.saved_locations || []), { label: locLabel, address: locAddress.trim() }];
                    await updateCustomerProfile({ saved_locations: updated });
                    setProfile({ ...profile, saved_locations: updated });
                    setLocAddress("");
                    setStatusMsg("Saved location added.");
                  }}
                  className="px-3 py-1.5 rounded-lg bg-slate-900 text-white font-semibold"
                >
                  Save Location
                </button>
              </div>
              {(profile.saved_locations || []).map((loc: any, i: number) => (
                <div key={i} className="p-2 rounded bg-slate-50 border border-slate-200 flex items-center justify-between gap-2">
                  <div>
                    <span className="font-semibold">{loc.label}</span>{" "}
                    <span className="text-slate-500">{loc.address}</span>
                  </div>
                  <button
                    type="button"
                    onClick={async () => {
                      const updated = (profile.saved_locations || []).filter((_: any, idx: number) => idx !== i);
                      await updateCustomerProfile({ saved_locations: updated });
                      setProfile({ ...profile, saved_locations: updated });
                      setStatusMsg("Saved location removed.");
                    }}
                    className="text-rose-600 hover:underline font-medium"
                  >
                    Remove
                  </button>
                </div>
              ))}
              <div className="pt-2">
                <button
                  type="button"
                  onClick={async () => {
                    if (window.confirm("Anonymize personal contact & location data and remove draft lists?")) {
                      await deleteCustomerAccount();
                      setStatusMsg("Personal PII anonymized and draft lists cleared.");
                      await load();
                    }
                  }}
                  className="px-3 py-1.5 rounded border border-rose-200 text-rose-600 hover:bg-rose-50 font-semibold"
                >
                  Anonymize & Clear Personal Data
                </button>
              </div>
            </div>
          </div>

          {/* Notification Centre */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Bell className="w-4 h-4 text-amber-600" /> In-App Notification Centre (
                {notifs.filter((n) => !n.is_read).length} unread / {notifs.length})
              </h3>
              {notifs.some((n) => !n.is_read) && (
                <button
                  type="button"
                  onClick={async () => {
                    await markAllNotificationsRead();
                    await load();
                  }}
                  className="text-xs text-blue-600 hover:underline font-semibold"
                >
                  Mark all read
                </button>
              )}
            </div>
            <div className="space-y-2 max-h-[460px] overflow-y-auto">
              {notifs.map((n) => (
                <div
                  key={n.id}
                  className={`p-3 rounded-lg border text-xs ${
                    n.is_read ? "bg-slate-50 border-slate-200" : "bg-blue-50/50 border-blue-200"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-900">{n.title}</span>
                    {!n.is_read && (
                      <button
                        onClick={async () => {
                          await markNotificationRead(n.id);
                          await load();
                        }}
                        className="text-blue-600 hover:underline font-semibold"
                      >
                        Mark read
                      </button>
                    )}
                  </div>
                  <p className="text-slate-600 mt-1">{n.message}</p>
                </div>
              ))}
              {notifs.length === 0 && <p className="text-xs text-slate-500">No notifications yet.</p>}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
