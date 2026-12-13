package main

import (
	"archive/zip"
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"
	"time"

	"go.yaml.in/yaml/v3"
)

const (
	repoDiscussionsBase = "https://github.com/TFoolOne/LOTM-Reader/discussions/"
)

var (
	imageExtension     = regexp.MustCompile(`\.(jpe?g|png|webp)`)
	leadingChapterH2   = regexp.MustCompile(`(?m)^##\s+Cap[ií]tulo[^\n]*\n+`)
	internalH3Heading  = regexp.MustCompile(`(?m)^###\s+`)
	nonSlugDot         = regexp.MustCompile(`[^a-zA-Z0-9._-]+`)
	partePrefixPattern = regexp.MustCompile(`^(Parte\s+[IVX0-9]+\s*-\s*)`)
)

type dangoPart struct {
	WebIndex int    `json:"web_index"`
	Label    string `json:"label"`
}

type dangoMALChapter struct {
	MALChapter int         `json:"mal_chapter"`
	Title      string      `json:"title"`
	Parts      []dangoPart `json:"parts"`
}

type dangoVolume struct {
	Position    int               `json:"position"`
	Act         int               `json:"act"`
	Title       string            `json:"title"`
	ShortTitle  string            `json:"short_title"`
	Slug        string            `json:"slug"`
	MALChapters []dangoMALChapter `json:"mal_chapters"`
}

type dangoConfig struct {
	MALURL  string        `json:"mal_url"`
	Volumes []dangoVolume `json:"volumes"`
}

type epubVariant struct {
	name, folder, ext, format string
}

var defaultEPUBVariants = []epubVariant{
	{"Default", "images_default", ".webp", "epub3"},
	{"Legacy", "images_legacy", ".jpg", "epub2"},
}

type volumeMeta struct {
	section string
	title   string
	pos     int
}

var bookVolumes = map[string][]volumeMeta{
	"lotm": {
		{"vol1", "Volumen 1: Payaso", 1},
		{"vol2", "Volumen 2: Sin Rostro", 2},
		{"vol3", "Volumen 3: Viajero", 3},
		{"vol4", "Volumen 4: Inmortal", 4},
		{"vol5", "Volumen 5: Sacerdote Rojo", 5},
		{"vol6", "Volumen 6: Buscador de Luz", 6},
		{"vol7", "Volumen 7: El Colgado", 7},
		{"vol8", "Volumen 8: El Loco", 8},
	},
	"coi": {
		{"vol1", "Volumen 1: Pesadilla", 1},
		{"vol2", "Volumen 2: Buscador de Luz", 2},
		{"vol3", "Volumen 3: Conspirador", 3},
		{"vol4", "Volumen 4: Pecador", 4},
		{"vol5", "Volumen 5: Demonia", 5},
		{"vol6", "Volumen 6: Tejedor de sueños", 6},
		{"vol7", "Volumen 7: Segunda Ley", 7},
		{"vol8", "Volumen 8: Eón Eterno", 8},
	},
}

func chapterFooter(discussion string) string {
	return fmt.Sprintf("\n\n___\n- [Leer comentarios](%s%s)\n\n", repoDiscussionsBase, discussion)
}

func formatChapterMarkdown(p post) (string, error) {
	discussion := field(p.Meta, "discussion")
	if discussion == "" {
		return "", fmt.Errorf("%s: missing discussion", p.Path)
	}
	return strings.TrimSpace(p.Content) + chapterFooter(discussion), nil
}

func epubContent(b book, date string) (string, error) {
	sections := map[string]*strings.Builder{}
	for _, p := range b.Chapters {
		section := field(p.Meta, "section")
		if section == "" {
			return "", fmt.Errorf("%s: missing section", p.Path)
		}
		if sections[section] == nil {
			sections[section] = &strings.Builder{}
		}
		formatted, err := formatChapterMarkdown(p)
		if err != nil {
			return "", err
		}
		sections[section].WriteString(formatted)
	}
	content := strings.ReplaceAll(b.Master.Content, "{{DATE}}", date)
	var unmatched []string
	for section, chapters := range sections {
		marker := "<!-- [" + section + "] -->"
		if strings.Contains(content, marker) {
			content = strings.ReplaceAll(content, marker, chapters.String())
		} else {
			unmatched = append(unmatched, section)
		}
	}
	sort.Strings(unmatched)
	for _, section := range unmatched {
		content += "\n\n# " + strings.ToUpper(section) + " {epub:type=titlepage .epub-invis}\n" + sections[section].String()
	}
	return content, nil
}

func bookTitle(b book) (string, error) {
	titles, ok := b.Master.Meta["title"].([]any)
	if ok && len(titles) > 0 {
		if title, ok := titles[0].(map[string]any); ok {
			if text := field(title, "text"); safeComponent(text) {
				return text, nil
			}
		}
	}
	return "", fmt.Errorf("%s: missing or invalid title", b.Master.Path)
}

func dotSlug(s string) string {
	s = strings.ReplaceAll(s, " ", ".")
	return nonSlugDot.ReplaceAllString(s, ".")
}

func cloneMetaMap(src map[string]any) map[string]any {
	out := make(map[string]any, len(src))
	for k, v := range src {
		out[k] = v
	}
	return out
}

func yamlHeader(meta map[string]any) (string, error) {
	raw, err := yaml.Marshal(meta)
	if err != nil {
		return "", err
	}
	return strings.TrimSpace(string(raw)), nil
}

func prepareVariantMarkdown(content string, v epubVariant) string {
	current := strings.ReplaceAll(content, "{{TYPE}}", v.name)
	current = strings.ReplaceAll(current, "../../../images", "./"+v.folder)
	return imageExtension.ReplaceAllString(current, v.ext)
}

func resolveCoverPath(root, bookID string, v epubVariant, volPos int) string {
	if volPos > 0 {
		candidate := filepath.Join(root, v.folder, bookID, fmt.Sprintf("vol_%d%s", volPos, v.ext))
		if _, err := os.Stat(candidate); err == nil {
			return fmt.Sprintf("./%s/%s/vol_%d%s", v.folder, bookID, volPos, v.ext)
		}
	}
	return fmt.Sprintf("./%s/%s/cover%s", v.folder, bookID, v.ext)
}

func buildVolumeNormalContent(b book, vm volumeMeta, chapters []post, mainTitle, date string) (string, map[string]any, error) {
	var body strings.Builder
	fmt.Fprintf(&body, "# Nota de la Edición {epub:type=foreword}\n\n")
	fmt.Fprintf(&body, "**%s — %s (GapMoe)** (%s). Edición en español corregida e ilustrada.\n\n", mainTitle, vm.title, date)
	fmt.Fprintf(&body, "# %s {epub:type=titlepage .epub-invis}\n\n", vm.title)
	for _, p := range chapters {
		formatted, err := formatChapterMarkdown(p)
		if err != nil {
			return "", nil, err
		}
		body.WriteString(formatted)
	}
	meta := cloneMetaMap(b.Master.Meta)
	volTitle := fmt.Sprintf("%s — %s", mainTitle, vm.title)
	meta["title"] = []map[string]string{{"type": "main", "text": volTitle}}
	meta["identifier"] = []map[string]string{{"scheme": "URN", "text": fmt.Sprintf("urn:uuid:lotm-reader-%s-gapmoe-vol-%02d", b.ID, vm.pos)}}
	meta["belongs-to-collection"] = mainTitle
	meta["group-position"] = vm.pos
	return body.String(), meta, nil
}

func buildDangoVolumeContent(b book, dv dangoVolume, chapterByIdx map[int]post, date string) (string, map[string]any, error) {
	var body strings.Builder
	fmt.Fprintf(&body, "# Nota de la Edición {epub:type=foreword}\n\n")
	fmt.Fprintf(&body, "**%s** (Edición GapMoe, %s).\n\n", dv.Title, date)
	fmt.Fprintf(&body, "Edición española unificada y adaptada a la terminología del donghua, estructurada en 18 volúmenes para sincronización con MyAnimeList y compatibilidad con **Dango**. Cada parte cuenta con subtítulo navegable directo en el índice.\n\n")
	fmt.Fprintf(&body, "# %s {epub:type=titlepage .epub-invis}\n\n", dv.ShortTitle)

	for _, mc := range dv.MALChapters {
		fmt.Fprintf(&body, "## %s\n\n", mc.Title)
		for idx, part := range mc.Parts {
			p, ok := chapterByIdx[part.WebIndex]
			if !ok {
				return "", nil, fmt.Errorf("missing web chapter %d for MAL %s", part.WebIndex, mc.Title)
			}
			// Keep the Parte roman prefix from Dango mapping while pairing it with the cleaned chapter title when available.
			partHeading := part.Label
			if cleanTitle := field(p.Meta, "title"); cleanTitle != "" {
				if m := partePrefixPattern.FindStringSubmatch(part.Label); len(m) == 2 {
					partHeading = m[1] + cleanTitle
				}
			}
			fmt.Fprintf(&body, "### %s {#part_%d .subchapter-title}\n\n", partHeading, idx+1)
			cleaned := strings.TrimSpace(p.Content)
			cleaned = leadingChapterH2.ReplaceAllString(cleaned, "")
			cleaned = internalH3Heading.ReplaceAllString(cleaned, "#### ")
			discussion := field(p.Meta, "discussion")
			if discussion == "" {
				return "", nil, fmt.Errorf("%s: missing discussion", p.Path)
			}
			body.WriteString(cleaned)
			body.WriteString(chapterFooter(discussion))
		}
	}

	meta := cloneMetaMap(b.Master.Meta)
	meta["title"] = []map[string]string{{"type": "main", "text": dv.Title}}
	meta["identifier"] = []map[string]string{{"scheme": "URN", "text": fmt.Sprintf("urn:uuid:lotm-reader-lotm-gapmoe-mal-%02d", dv.Position)}}
	meta["description"] = fmt.Sprintf("%s. Edición GapMoe ilustrada en 18 volúmenes compatible con Dango y MyAnimeList.", dv.Title)
	meta["subject"] = []map[string]string{{"text": "Fantasía"}, {"text": "Misterio"}, {"text": "Steampunk"}, {"text": "Transmigración"}, {"text": "novel"}}
	meta["belongs-to-collection"] = "Lord of the Mysteries"
	meta["group-position"] = dv.Position
	return body.String(), meta, nil
}

// patchEPUBSeriesMetadata injects Calibre/Dango/MAL metadata into content.opf inside a Pandoc EPUB.
func patchEPUBSeriesMetadata(epubPath, seriesName string, pos int, malURL string) error {
	raw, err := os.ReadFile(epubPath)
	if err != nil {
		return err
	}
	zr, err := zip.NewReader(bytes.NewReader(raw), int64(len(raw)))
	if err != nil {
		return err
	}
	var opfPath string
	for _, f := range zr.File {
		if f.Name == "META-INF/container.xml" {
			rc, err := f.Open()
			if err != nil {
				return err
			}
			cBytes, _ := io.ReadAll(rc)
			rc.Close()
			if m := regexp.MustCompile(`full-path="([^"]+)"`).FindSubmatch(cBytes); len(m) == 2 {
				opfPath = string(m[1])
			}
		}
	}
	if opfPath == "" {
		return fmt.Errorf("%s: missing container.xml rootfile", epubPath)
	}

	var outBuf bytes.Buffer
	zw := zip.NewWriter(&outBuf)

	writeEntry := func(f *zip.File, data []byte) error {
		hdr := f.FileHeader
		if f.Name == "mimetype" {
			hdr.Method = zip.Store
		} else {
			hdr.Method = zip.Deflate
		}
		w, err := zw.CreateHeader(&hdr)
		if err != nil {
			return err
		}
		_, err = w.Write(data)
		return err
	}

	// Ensure mimetype is written first per OCF spec.
	for _, f := range zr.File {
		if f.Name != "mimetype" {
			continue
		}
		rc, err := f.Open()
		if err != nil {
			return err
		}
		data, err := io.ReadAll(rc)
		rc.Close()
		if err != nil {
			return err
		}
		if err := writeEntry(f, data); err != nil {
			return err
		}
	}

	for _, f := range zr.File {
		if f.Name == "mimetype" {
			continue
		}
		rc, err := f.Open()
		if err != nil {
			return err
		}
		data, err := io.ReadAll(rc)
		rc.Close()
		if err != nil {
			return err
		}
		if f.Name == opfPath {
			opf := string(data)
			var extra strings.Builder
			if !strings.Contains(opf, ">novel</dc:subject>") {
				extra.WriteString("    <dc:subject>novel</dc:subject>\n")
			}
			if malURL != "" && !strings.Contains(opf, `id="kodango-mal"`) {
				extra.WriteString(fmt.Sprintf(`    <dc:identifier id="kodango-mal">%s</dc:identifier>`+"\n", malURL))
			}
			if !strings.Contains(opf, `name="calibre:series"`) {
				extra.WriteString(fmt.Sprintf(`    <meta name="calibre:series" content="%s" />`+"\n", seriesName))
				extra.WriteString(fmt.Sprintf(`    <meta name="calibre:series_index" content="%d" />`+"\n", pos))
			}
			if !strings.Contains(opf, "belongs-to-collection") {
				extra.WriteString(fmt.Sprintf(`    <meta property="belongs-to-collection" id="series">%s</meta>`+"\n", seriesName))
				extra.WriteString(`    <meta refines="#series" property="collection-type">series</meta>` + "\n")
				extra.WriteString(fmt.Sprintf(`    <meta refines="#series" property="group-position">%d</meta>`+"\n", pos))
			}
			if extra.Len() > 0 {
				opf = strings.Replace(opf, "</metadata>", extra.String()+"  </metadata>", 1)
			}
			data = []byte(opf)
		}
		if err := writeEntry(f, data); err != nil {
			return err
		}
	}
	if err := zw.Close(); err != nil {
		return err
	}
	return os.WriteFile(epubPath, outBuf.Bytes(), 0644)
}

func loadDangoConfig(root string) (dangoConfig, error) {
	data, err := os.ReadFile(filepath.Join(root, "scripts", "dango_mal_volumes.json"))
	if err != nil {
		return dangoConfig{}, err
	}
	var cfg dangoConfig
	if err := json.Unmarshal(data, &cfg); err != nil {
		return dangoConfig{}, err
	}
	return cfg, nil
}

type epubJob struct {
	mdPath    string
	epubPath  string
	header    string
	body      string
	variant   epubVariant
	coverPath string
	series    string
	pos       int
	malURL    string
}

func buildEPUB(ctx context.Context, root, binary string, workers int) error {
	if _, err := exec.LookPath(binary); err != nil {
		return err
	}
	books, err := loadBooks(root, "epub")
	if err != nil {
		return err
	}
	output := filepath.Join(root, "epub")
	if err := os.MkdirAll(output, 0755); err != nil {
		return err
	}

	date := time.Now().Format("January 02, 2006")
	var jobs []epubJob

	for _, b := range books {
		title, err := bookTitle(b)
		if err != nil {
			return err
		}

		if strings.EqualFold(b.TL, "GapMoe") {
			// Mode 1: Normal edition divided by story volumes (Vol 1..8)
			bySection := map[string][]post{}
			chapterByIdx := map[int]post{}
			for _, p := range b.Chapters {
				sec := field(p.Meta, "section")
				if sec == "" {
					sec = "vol1"
				}
				bySection[sec] = append(bySection[sec], p)
				if idx, err := chapterIndex(p); err == nil {
					chapterByIdx[idx] = p
				}
			}
			vols := bookVolumes[b.ID]
			for _, vm := range vols {
				chaps := bySection[vm.section]
				if len(chaps) == 0 {
					continue
				}
				content, meta, err := buildVolumeNormalContent(b, vm, chaps, title, date)
				if err != nil {
					return err
				}
				hdr, err := yamlHeader(meta)
				if err != nil {
					return err
				}
				for _, v := range defaultEPUBVariants {
					mdPath := filepath.Join(output, fmt.Sprintf("%s_GapMoe_Vol%d_%s.md", b.ID, vm.pos, v.name))
					epubName := fmt.Sprintf("%s.-.GapMoe.Vol.%d.%s.epub", dotSlug(title), vm.pos, v.name)
					jobs = append(jobs, epubJob{
						mdPath:    mdPath,
						epubPath:  filepath.Join(output, epubName),
						header:    hdr,
						body:      prepareVariantMarkdown(content, v),
						variant:   v,
						coverPath: resolveCoverPath(root, b.ID, v, vm.pos),
						series:    title,
						pos:       vm.pos,
					})
				}
			}

			// Mode 2: 18-volume MyAnimeList + Dango compatible edition for LOTM GapMoe
			if b.ID == "lotm" {
				cfg, err := loadDangoConfig(root)
				if err != nil {
					return err
				}
				for _, dv := range cfg.Volumes {
					content, meta, err := buildDangoVolumeContent(b, dv, chapterByIdx, date)
					if err != nil {
						return err
					}
					hdr, err := yamlHeader(meta)
					if err != nil {
						return err
					}
					for _, v := range defaultEPUBVariants {
						mdPath := filepath.Join(output, fmt.Sprintf("lotm_GapMoe_MAL_%02d_%s.md", dv.Position, v.name))
						epubName := fmt.Sprintf("Lord.of.the.Mysteries.-.GapMoe.MAL.Vol.%02d.%s.epub", dv.Position, v.name)
						jobs = append(jobs, epubJob{
							mdPath:    mdPath,
							epubPath:  filepath.Join(output, epubName),
							header:    hdr,
							body:      prepareVariantMarkdown(content, v),
							variant:   v,
							coverPath: resolveCoverPath(root, b.ID, v, dv.Position),
							series:    "Lord of the Mysteries",
							pos:       dv.Position,
							malURL:    cfg.MALURL,
						})
					}
				}
			}
			continue
		}

		// Standard full-book EPUB for Nova / Skynovels
		content, err := epubContent(b, date)
		if err != nil {
			return err
		}
		for _, v := range defaultEPUBVariants {
			mdPath := filepath.Join(output, b.ID+"_"+b.TL+"_"+v.name+".md")
			epubName := fmt.Sprintf("%s.-.%s.%s.epub", dotSlug(title), dotSlug(b.TL), v.name)
			jobs = append(jobs, epubJob{
				mdPath:    mdPath,
				epubPath:  filepath.Join(output, epubName),
				header:    b.Master.Header,
				body:      prepareVariantMarkdown(content, v),
				variant:   v,
				coverPath: resolveCoverPath(root, b.ID, v, 0),
			})
		}
	}

	if workers < 1 {
		workers = 1
	}
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	ch := make(chan epubJob)
	var wg sync.WaitGroup
	var firstErr error
	var once sync.Once

	for range min(workers, len(jobs)) {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for job := range ch {
				if ctx.Err() != nil {
					continue
				}
				err := func() error {
					if err := os.WriteFile(job.mdPath, []byte("---\n"+job.header+"\n---\n\n"+job.body), 0644); err != nil {
						return err
					}
					cmd := exec.CommandContext(ctx, binary, job.mdPath, "-o", job.epubPath,
						"--to="+job.variant.format, "--css", "./scripts/epub.css", "--toc", "--toc-depth=3", "--split-level=2",
						"--epub-cover-image="+job.coverPath, "--epub-title-page=false")
					cmd.Dir, cmd.Stdout, cmd.Stderr = root, os.Stdout, os.Stderr
					if err := cmd.Run(); err != nil {
						return fmt.Errorf("%s: %w", job.epubPath, err)
					}
					if job.series != "" {
						if err := patchEPUBSeriesMetadata(job.epubPath, job.series, job.pos, job.malURL); err != nil {
							return fmt.Errorf("patch OPF %s: %w", job.epubPath, err)
						}
					}
					fmt.Printf("Created %s\n", job.epubPath)
					return nil
				}()
				if err != nil {
					once.Do(func() { firstErr = err; cancel() })
				}
			}
		}()
	}

	for _, job := range jobs {
		select {
		case ch <- job:
		case <-ctx.Done():
		}
		if ctx.Err() != nil {
			break
		}
	}
	close(ch)
	wg.Wait()
	if firstErr != nil {
		return firstErr
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	return nil
}
