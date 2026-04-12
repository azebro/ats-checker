"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { ProfileSelector } from "@/components/ProfileSelector";
import { getProfiles } from "@/lib/api";
import type { MarketProfile } from "@/lib/types";
import { useValidation } from "@/hooks/useValidation";

const MAX_FILE_SIZE = 5 * 1024 * 1024;
const MAX_JD_LENGTH = 50_000;
const ACCEPTED_TYPES = [".pdf", ".docx"];

function sortProfiles(profiles: MarketProfile[]): MarketProfile[] {
  return [...profiles].sort((left, right) => {
    if (left.profile_id === "uk") {
      return -1;
    }
    if (right.profile_id === "uk") {
      return 1;
    }
    return left.name.localeCompare(right.name);
  });
}

function validateFile(file: File | null): string | null {
  if (!file) {
    return "Choose a PDF or DOCX file to continue.";
  }

  const lowerName = file.name.toLowerCase();
  const matchesExtension = ACCEPTED_TYPES.some((extension) => lowerName.endsWith(extension));

  if (!matchesExtension) {
    return "Only PDF and DOCX files are supported.";
  }

  if (file.size > MAX_FILE_SIZE) {
    return "The CV file must be 5MB or smaller.";
  }

  return null;
}

export function UploadForm() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement | null>(null);
  const { upload, state, error } = useValidation();
  const [profiles, setProfiles] = useState<MarketProfile[]>([]);
  const [profileId, setProfileId] = useState("uk");
  const [file, setFile] = useState<File | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [showJobDescription, setShowJobDescription] = useState(false);
  const [jobDescription, setJobDescription] = useState("");

  useEffect(() => {
    let mounted = true;

    async function loadProfiles() {
      try {
        const nextProfiles = sortProfiles(await getProfiles());
        if (!mounted) {
          return;
        }
        setProfiles(nextProfiles);
      } catch (caughtError) {
        if (!mounted) {
          return;
        }
        setProfiles([
          {
            profile_id: "uk",
            name: "United Kingdom",
            max_pages: 2,
            photo_policy: "discouraged",
            date_format: "Month YYYY",
            languages: ["en"],
            validation_rules: {},
            heading_synonyms: {}
          }
        ]);
        setProfileError(
          caughtError instanceof Error
            ? caughtError.message
            : "Market profiles could not be loaded."
        );
      }
    }

    void loadProfiles();

    return () => {
      mounted = false;
    };
  }, []);

  const activeError = localError ?? error ?? profileError;
  const isSubmitting = state === "uploading";
  const jdLength = jobDescription.length;
  const selectedProfile = useMemo(
    () => profiles.find((profile) => profile.profile_id === profileId) ?? null,
    [profileId, profiles]
  );

  function assignFile(nextFile: File | null) {
    const validationError = validateFile(nextFile);
    setFile(validationError ? null : nextFile);
    setLocalError(validationError);
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const validationError = validateFile(file);
    if (validationError) {
      setLocalError(validationError);
      return;
    }

    if (jdLength > MAX_JD_LENGTH) {
      setLocalError("The job description cannot exceed 50,000 characters.");
      return;
    }

    if (!file) {
      return;
    }

    setLocalError(null);

    try {
      const jobId = await upload(
        file,
        jobDescription.trim().length > 0 ? jobDescription : undefined,
        profileId
      );
      router.push(`/results/${jobId}`);
    } catch (caughtError) {
      setLocalError(
        caughtError instanceof Error ? caughtError.message : "Upload failed unexpectedly."
      );
    }
  }

  return (
    <section className="panel relative p-6 sm:p-8" aria-labelledby="upload-form-title">
      <div className="absolute inset-x-8 top-0 h-px bg-gradient-to-r from-transparent via-primary-300 to-transparent" />
      <div className="space-y-6">
        <div className="space-y-2">
          <h2 id="upload-form-title" className="text-2xl font-semibold text-slate-950">
            Upload a CV
          </h2>
          <p className="text-sm leading-6 text-slate-600">
            PDF and DOCX only. Add a job description if you want keyword alignment and gap analysis.
          </p>
        </div>

        <form className="space-y-5" onSubmit={handleSubmit}>
          <div
            aria-label="Upload CV file"
            className={`rounded-[24px] border-2 border-dashed px-5 py-7 text-center transition ${
              dragActive
                ? "border-primary-500 bg-primary-50"
                : "border-slate-300 bg-white/70 hover:border-slate-400"
            }`}
            onDragEnter={(event) => {
              event.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={(event) => {
              event.preventDefault();
              setDragActive(false);
            }}
            onDragOver={(event) => {
              event.preventDefault();
              setDragActive(true);
            }}
            onDrop={(event) => {
              event.preventDefault();
              setDragActive(false);
              assignFile(event.dataTransfer.files.item(0));
            }}
            role="button"
            tabIndex={0}
            onClick={() => {
              inputRef.current?.click();
            }}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                inputRef.current?.click();
              }
            }}
          >
            <input
              ref={inputRef}
              accept=".pdf,.docx"
              className="hidden"
              onChange={(event) => {
                assignFile(event.target.files?.item(0) ?? null);
              }}
              type="file"
            />
            <p className="text-base font-semibold text-slate-900">Drop the CV here or browse</p>
            <p className="mt-2 text-sm text-slate-600">Maximum size 5MB. Best results come from clean text PDFs or DOCX files.</p>
            {file ? (
              <p className="mt-4 inline-flex rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-sm font-medium text-emerald-700">
                {`${file.name} · ${(file.size / 1024 / 1024).toFixed(2)} MB`}
              </p>
            ) : null}
          </div>

          <ProfileSelector
            profiles={profiles.length > 0 ? profiles : []}
            value={profileId}
            onChange={setProfileId}
            disabled={profiles.length === 0 || isSubmitting}
          />

          <div className="space-y-3 rounded-[24px] border border-slate-200 bg-white/60 p-4">
            <div className="flex items-center justify-between gap-4">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Optional job description</h3>
                <p className="text-xs leading-5 text-slate-500">
                  Add target-role text to unlock full scoring and skill gap analysis.
                </p>
              </div>
              <button
                className="rounded-full border border-slate-300 px-3 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-700 transition hover:border-slate-400 hover:text-slate-950"
                onClick={() => {
                  setShowJobDescription((current) => !current);
                }}
                type="button"
              >
                {showJobDescription ? "Hide" : "Add JD"}
              </button>
            </div>

            {showJobDescription ? (
              <label className="block space-y-2">
                <span className="sr-only">Job description text</span>
                <textarea
                  className="min-h-40 w-full resize-y rounded-2xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-900 shadow-sm"
                  maxLength={MAX_JD_LENGTH}
                  onChange={(event) => {
                    setJobDescription(event.target.value);
                  }}
                  placeholder="Paste the vacancy or job description here."
                  value={jobDescription}
                />
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>
                    {selectedProfile
                      ? `Using ${selectedProfile.name} conventions.`
                      : "Using selected profile conventions."}
                  </span>
                  <span>{`${jdLength.toLocaleString()} / ${MAX_JD_LENGTH.toLocaleString()}`}</span>
                </div>
              </label>
            ) : null}
          </div>

          {activeError ? (
            <p className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {activeError}
            </p>
          ) : null}

          <button
            className="inline-flex w-full items-center justify-center rounded-full bg-slate-950 px-5 py-3.5 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-400"
            disabled={isSubmitting}
            type="submit"
          >
            {isSubmitting ? "Uploading CV..." : "Validate CV"}
          </button>
        </form>
      </div>
    </section>
  );
}