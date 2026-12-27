export type GalleryCategory =
  | "scenes"
  | "characters"
  | "artworks"
  | "locations"
  | "artifacts"
  | "pathways";

export interface GalleryItem {
  id: string;
  src: string;
  caption: string;
  category: GalleryCategory;
  chapterSlug: number;
  chapterTitle: string;
  width: number;
  height: number;
  spoiler: boolean;
  /** Web-only misc artwork, not canon. Shown with a non-canon badge; never in the EPUB. */
  misc?: boolean;
}

export interface GalleryVolume {
  id: string;
  number: number;
  roman: string;
  label: string;
  title: string;
  cover: string;
  chapterRange: [number, number];
  items: GalleryItem[];
}

export type GalleryBookId = "lotm" | "coi";

export interface GalleryBook {
  id: GalleryBookId;
  shortTitle: string;
  title: string;
  cover?: string;
  volumes: GalleryVolume[];
}

export interface GalleryData {
  books: Record<GalleryBookId, GalleryBook>;
}

export interface CategoryMeta {
  id: GalleryCategory;
  label: string;
  icon: string;
  badgeClass: string;
}

export const CATEGORY_LIST: CategoryMeta[] = [
  {
    id: "scenes",
    label: "Scenes",
    icon: "material-symbols:auto-stories-outline-rounded",
    badgeClass: "badge-primary",
  },
  {
    id: "characters",
    label: "Characters",
    icon: "material-symbols:person-outline-rounded",
    badgeClass: "badge-secondary",
  },
  {
    id: "artworks",
    label: "Artworks",
    icon: "material-symbols:palette-outline",
    badgeClass: "badge-accent",
  },
  {
    id: "locations",
    label: "Locations",
    icon: "material-symbols:landscape-outline-rounded",
    badgeClass: "badge-info",
  },
  {
    id: "artifacts",
    label: "Artifacts",
    icon: "material-symbols:auto-awesome-outline-rounded",
    badgeClass: "badge-success",
  },
  {
    id: "pathways",
    label: "Pathways",
    icon: "mdi:cards-outline",
    badgeClass: "badge-warning",
  },
];

export const CATEGORY_MAP: Record<GalleryCategory, CategoryMeta> = Object.fromEntries(
  CATEGORY_LIST.map((cat) => [cat.id, cat])
) as Record<GalleryCategory, CategoryMeta>;
