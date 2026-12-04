import type { Copy, PageId } from "../../types";

interface BranchedMenuProps {
  activePage: PageId;
  copy: Copy;
  onNavigate: (page: PageId) => void;
}

const groups: { title: string; links: PageId[] }[] = [
  { title: "planGroup", links: ["overview", "building"] },
  { title: "actGroup", links: ["plan", "maintenance"] },
  { title: "trackGroup", links: ["impact"] },
];

export default function BranchedMenu({
  activePage,
  copy,
  onNavigate,
}: BranchedMenuProps) {
  return (
    <nav aria-label={copy.mobileNav} className="branched-menu">
      {groups.map((group) => (
        <div className="branched-menu__branch" key={group.title}>
          <span className="branched-menu__label">{copy[group.title]}</span>
          <div className="branched-menu__links">
            {group.links.map((page) => (
              <button
                aria-current={activePage === page ? "page" : undefined}
                className={`nav-link${activePage === page ? " is-active" : ""}`}
                key={page}
                onClick={() => onNavigate(page)}
                type="button"
              >
                <span aria-hidden="true" className={`nav-mark nav-mark--${page}`} />
                {copy[page]}
              </button>
            ))}
          </div>
        </div>
      ))}
    </nav>
  );
}
