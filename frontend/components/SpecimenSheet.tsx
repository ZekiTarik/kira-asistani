// The hero's live example: clauses from a real template contract, marked up the way a lawyer
// marks a paper contract. It also works as the legend for the three pens used in the report.
// On page load the pens draw, then the margin notes appear (the page's single orchestrated
// animation; disabled when the visitor prefers reduced motion).

const SPECIMEN = [
  {
    id: "2",
    text: "Kiracı, kiralananı özenle kullanmak zorundadır.",
    note: "TBK 316 ile uyumlu.",
    pen: "",
    noteColor: "text-check border-check",
    delay: 0.2,
  },
  {
    id: "3",
    text: "Kira bedeline her yıl yüzde 50 zam yapılır.",
    note: "TBK 344: Artış, son on iki ayın TÜFE ortalamasını geçemez.",
    pen: "pen-red specimen-pen",
    noteColor: "text-red-pen border-red-pen",
    delay: 0.5,
  },
  {
    id: "4",
    text: "Kiracı, kiralananı aldığı şekilde teslim etmek zorundadır.",
    note: "TBK 334: Olağan eskimeden kiracı sorumlu tutulamaz.",
    pen: "pen-yellow",
    noteColor: "text-amber-ink border-highlight",
    delay: 1.3,
  },
  {
    id: "5",
    text: "Kiracı depozito olarak 6 aylık kira bedelini kiraya verene peşin öder.",
    note: "TBK 342: Güvence en fazla üç aylık kira olabilir ve bankaya yatırılır.",
    pen: "pen-red specimen-pen",
    noteColor: "text-red-pen border-red-pen",
    delay: 2.1,
  },
];

export default function SpecimenSheet() {
  return (
    <figure
      aria-label="Örnek: işaretlenmiş kira sözleşmesi maddeleri"
      className="relative border border-rule bg-sheet shadow-[8px_8px_0_var(--color-rule)]"
    >
      <div className="ruled px-6 pt-8 pb-8 font-serif text-[1.0625rem] sm:px-8">
        {SPECIMEN.map((clause, i) => (
          <div
            key={clause.id}
            className={`grid gap-x-6 sm:grid-cols-[minmax(0,1fr)_12.5rem] ${i > 0 ? "mt-[var(--line)]" : ""}`}
          >
            <p>
              {clause.id}-{" "}
              <span className={clause.pen} style={{ animationDelay: `${clause.delay}s` }}>
                {clause.text}
              </span>
            </p>
            <p
              className={`specimen-note border-l border-dotted pl-3 font-sans text-sm leading-[var(--line)] ${clause.noteColor}`}
              style={{ animationDelay: `${clause.delay + 0.7}s` }}
            >
              {clause.note}
            </p>
          </div>
        ))}
      </div>
      <figcaption className="border-t border-rule px-6 py-3 text-sm text-ink-soft sm:px-8">
        Gerçek bir matbu kira sözleşmesinden alınmış maddeler. Kırmızı: kanuna aykırı, sarı: dikkat
        edilmeli, yeşil: kanuna uygun.
      </figcaption>
    </figure>
  );
}