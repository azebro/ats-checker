import { Footer } from "@/components/Footer";
import { UploadForm } from "@/components/UploadForm";

const highlights = [
  {
    title: "Four scored dimensions",
    body: "Parseability, section completeness, keyword alignment, and consistency are broken out so weak spots are obvious."
  },
  {
    title: "UK and European profiles",
    body: "Switch between market conventions such as UK, DACH, Nordics, Southern Europe, CEE, and Europass."
  },
  {
    title: "Privacy-first retention",
    body: "Uploaded data is processed for validation, available for export, and scheduled for deletion after 24 hours."
  }
];

export default function HomePage() {
  return (
    <main className="space-y-8 pb-10 sm:space-y-10">
      <section className="panel overflow-hidden px-6 py-8 sm:px-10 sm:py-12">
        <div className="grid gap-10 lg:grid-cols-[1.1fr_0.9fr] lg:items-start">
          <div className="space-y-6">
            <p className="eyebrow">Phase 3.3 Frontend</p>
            <div className="max-w-3xl space-y-4">
              <h1 className="text-4xl font-semibold leading-tight text-slate-950 sm:text-5xl lg:text-6xl">
                See how well a CV will survive ATS parsing before an application goes out.
              </h1>
              <p className="max-w-2xl text-base leading-7 text-slate-600 sm:text-lg">
                Upload a PDF or DOCX, add a job description when you want a full score, and review
                concrete fixes for structure, keywords, and UK or EU market conventions.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              {highlights.map((item) => (
                <article key={item.title} className="panel-muted p-5">
                  <h2 className="text-lg font-semibold text-slate-900">{item.title}</h2>
                  <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p>
                </article>
              ))}
            </div>
          </div>

          <UploadForm />
        </div>
      </section>

      <Footer />
    </main>
  );
}