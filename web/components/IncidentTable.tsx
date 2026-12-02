"use client";

import { CheckCircle2, Eye, ScanSearch } from "lucide-react";
import { buildSnapshotUrl } from "@/lib/api";
import type { Incident, ScanStatus } from "@/lib/types";
import { EventBadge } from "./EventBadge";

interface IncidentTableProps {
  incidents: Incident[];
  reviewedIds: Set<string>;
  status: ScanStatus;
  onInspectIncident: (incident: Incident) => void;
  onSelectSnapshot: (incident: Incident, triggerEl: HTMLElement | null) => void;
}

function padTwo(value: number): string {
  return String(Math.max(0, value)).padStart(2, "0");
}

export function IncidentTable({
  incidents,
  reviewedIds,
  status,
  onInspectIncident,
  onSelectSnapshot,
}: IncidentTableProps) {
  const totalCount = incidents.length;
  const reviewedCount = incidents.filter((inc) => reviewedIds.has(inc.id)).length;
  const pendingCount = Math.max(0, totalCount - reviewedCount);

  return (
    <div className="flex flex-col gap-5">
      {/* 3 KPI Stat Cards matching reference */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="navy-card rounded-2xl px-5 py-4">
          <div className="font-mono text-2xl font-bold text-accent-bright">
            {padTwo(totalCount)}
          </div>
          <div className="mt-1 text-xs font-medium text-muted">Total Kejadian</div>
        </div>

        <div className="navy-card rounded-2xl px-5 py-4">
          <div className="font-mono text-2xl font-bold text-accent-bright">
            {padTwo(reviewedCount)}
          </div>
          <div className="mt-1 text-xs font-medium text-muted">Sudah Ditinjau</div>
        </div>

        <div className="navy-card rounded-2xl px-5 py-4">
          <div className="font-mono text-2xl font-bold text-accent-bright">
            {padTwo(pendingCount)}
          </div>
          <div className="mt-1 text-xs font-medium text-muted">Belum Ditinjau</div>
        </div>
      </div>

      {/* Unified Detections Panel */}
      <section className="navy-card flex-1 rounded-2xl p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-fg">
              Deteksi Kejadian CCTV
            </h2>
            <p className="text-xs text-muted">
              Menampilkan seluruh momen tersaring secara berurutan. Klik baris untuk memutar video 5 detik sebelumnya.
            </p>
          </div>
        </div>

        {incidents.length === 0 ? (
          <div className="flex flex-col items-center justify-center gap-2.5 rounded-xl border border-border bg-[#091221]/60 px-4 py-14 text-center">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-accent/25 bg-[#0B3B2E] text-accent-bright">
              <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
            </div>
            <p className="text-sm font-medium text-fg">
              {status.state === "running"
                ? "Sedang menganalisis rekaman…"
                : "Belum ada kejadian terdeteksi"}
            </p>
            <p className="max-w-sm text-xs text-muted">
              {status.state === "idle"
                ? "Pilih berkas rekaman CCTV lalu tekan Mulai Analisis Video."
                : status.state === "done"
                  ? "Tidak ditemukan aktivitas signifikan pada rekaman ini."
                  : "Deteksi akan muncul otomatis di sini saat ditemukan."}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-border bg-[#091221]/60">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="bg-surface-2/80 text-[11px] font-semibold tracking-wider text-muted uppercase">
                <tr>
                  <th className="px-4 py-3">Waktu</th>
                  <th className="px-4 py-3">Keterangan & Objek</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Bukti</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-border">
                {incidents.map((inc) => {
                  const isReviewed = reviewedIds.has(inc.id);
                  return (
                    <tr
                      key={inc.id}
                      tabIndex={0}
                      onClick={() => onInspectIncident(inc)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          onInspectIncident(inc);
                        }
                      }}
                      className="cursor-pointer transition hover:bg-surface-2/70"
                    >
                      <td className="px-4 py-3.5 align-middle">
                        <div className="flex items-center gap-3">
                          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-accent/25 bg-[#0B3B2E] text-accent-bright">
                            <ScanSearch className="h-4 w-4" aria-hidden="true" />
                          </div>
                          <span className="font-mono text-sm font-semibold text-fg">
                            {inc.timestamp}
                          </span>
                        </div>
                      </td>

                      <td className="px-4 py-3.5 align-middle">
                        <div className="font-medium text-fg">{inc.eventLabel}</div>
                        <div className="mt-0.5 font-mono text-xs text-muted">
                          {inc.targetObject}
                          {inc.targetId !== null ? ` #${inc.targetId}` : ""}
                          {inc.personId !== null ? ` • Person #${inc.personId}` : ""}
                        </div>
                      </td>

                      <td className="px-4 py-3.5 align-middle">
                        <EventBadge reviewed={isReviewed} />
                      </td>

                      <td className="px-4 py-3.5 text-right align-middle">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            onSelectSnapshot(inc, e.currentTarget);
                          }}
                          aria-label={`Lihat snapshot kejadian pada ${inc.timestamp}`}
                          className="group relative inline-block h-[56px] w-[100px] overflow-hidden rounded-lg border border-border bg-black align-middle"
                        >
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img
                            src={buildSnapshotUrl(inc.snapshotUrl)}
                            alt={`Snapshot insiden pada ${inc.timestamp}`}
                            className="h-full w-full object-cover transition group-hover:scale-105"
                          />
                          <span className="absolute inset-0 flex items-center justify-center bg-bg/55 opacity-0 transition group-hover:opacity-100">
                            <Eye className="h-4 w-4 text-accent-bright" aria-hidden="true" />
                          </span>
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
