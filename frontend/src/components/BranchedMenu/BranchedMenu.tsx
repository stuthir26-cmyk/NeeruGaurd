import type { Copy, PageId } from "../../types";

interface BranchedMenuProps {
  activePage: PageId;
  copy: Copy;
  onNavigate: (page: PageId) => void;
  /** Open-task count shown as a badge after "Maintenance". */
  badges?: Partial<Record<PageId, number>>;
}

const groups: { title: string; links: PageId[] }[] = [
  { title: "planGroup", links: ["overview", "building", "plan"] },
  { title: "actGroup", links: ["maintenance"] },
  { title: "trackGroup", links: ["impact"] },
];

export const navIcons: Record<PageId, string> = {
  overview: "M3 10.5 10 4l7 6.5V17H12.5v-4h-5v4H3z",
  building: "M4 17V5.5L10 3l6 2.5V17M8 8h1M11 8h1M8 11h1M11 11h1M8.5 17v-3h3v3",
  plan: "M3 16h14M5 13l3.5-4 3 2.5L16 6",
  maintenance: "M12.5 3.5a3.5 3.5 0 0 0-3.3 4.6L3.8 13.5a1.4 1.4 0 0 0 2 2l5.4-5.4a3.5 3.5 0 0 0 4.6-3.3l-2 1.2-1.9-1.1V4.7z",
  impact: "M4 5h12M4 10h12M4 15h7M14 13.5l1.5 1.5 3-3",
};

export default function BranchedMenu({
  activePage,
  copy,
  onNavigate,
  badges = {},
}: BranchedMenuProps) {
  return (
    <nav aria-label={copy.mobileNav} className="branched-menu">
      {groups.map((group) => {
        const groupActive = group.links.includes(activePage);
        return (
          <div className={`branched-menu__branch${groupActive ? " has-active" : ""}`} key={group.title}>
            <span className="branched-menu__label">
              <span aria-hidden="true" className="branched-menu__node" />
              {copy[group.title]}
            </span>
            <ul className="branched-menu__links">
              {group.links.map((page) => {
                const active = activePage === page;
                const badge = badges[page];
                return (
                  <li key={page}>
                    <svg aria-hidden="true" className="branched-menu__twig" viewBox="0 0 20 40">
                      <path d="M1 -9 V14 Q1 20 7 20 H20" pathLength={1} />
                    </svg>
                    <button
                      aria-current={active ? "page" : undefined}
                      className={`nav-link${active ? " is-active" : ""}`}
                      onClick={() => onNavigate(page)}
                      type="button"
                    >
                      <svg aria-hidden="true" className="nav-icon" viewBox="0 0 20 20">
                        <path d={navIcons[page]} />
                      </svg>
                      <span className="nav-link__text">{copy[page]}</span>
                      {badge ? (
                        <span className="nav-badge">
                          {badge}
                          <span className="sr-only"> {copy.openTaskCount}</span>
                        </span>
                      ) : null}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        );
      })}
    </nav>
  );
}
