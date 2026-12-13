package main

import (
	"archive/zip"
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestSanitizeAndDiscordText(t *testing.T) {
	in := `Hello <script>alert(1)</script> <b>bold</b> <!-- hidden -->`
	got := sanitizeGitHub(in)
	if !strings.Contains(got, `\<script\>`) || !strings.Contains(got, `<b>bold</b>`) {
		t.Fatalf("unexpected sanitizeGitHub output: %q", got)
	}
	disc := discordText("## Heading\n>quote\n<!-- secret -->")
	if !strings.Contains(disc, "**Heading**") || !strings.Contains(disc, "> quote") || strings.Contains(disc, "secret") {
		t.Fatalf("unexpected discordText output: %q", disc)
	}
	if !containsTrigger("Watch out for Sp0iler here", []string{"spoiler"}) {
		t.Fatalf("expected trigger match for leet-speak spoiler")
	}
	if containsTrigger("despoiled", []string{"spoiler"}) {
		t.Fatalf("did not expect substring match inside unrelated word")
	}
}

func TestEpubContentAndFallback(t *testing.T) {
	b := book{
		Master: post{
			Meta:    map[string]any{"title": []any{map[string]any{"text": "Test"}}, "metaBook": "lotm", "metaTl": "GapMoe"},
			Content: "# Intro\n<!-- [vol1] -->",
			Path:    "0000.md",
		},
		ID: "lotm",
		TL: "GapMoe",
		Chapters: []post{
			{Meta: map[string]any{"section": "vol1", "discussion": "1", "index": 1}, Content: "## Cap 1", Path: "0001.md"},
			{Meta: map[string]any{"section": "vol2", "discussion": "2", "index": 2}, Content: "## Cap 2", Path: "0002.md"},
		},
	}
	out, err := epubContent(b, "December 13, 2026")
	if err != nil {
		t.Fatalf("epubContent failed: %v", err)
	}
	if !strings.Contains(out, "## Cap 1") || !strings.Contains(out, "## Cap 2") {
		t.Fatalf("missing chapters in epubContent: %s", out)
	}
	if !strings.Contains(out, "https://github.com/TFoolOne/LOTM-Reader/discussions/1") {
		t.Fatalf("expected updated repository discussions URL in footer")
	}
}

func TestPatchEPUBSeriesMetadata(t *testing.T) {
	dir := t.TempDir()
	epubPath := filepath.Join(dir, "sample.epub")

	var buf bytes.Buffer
	zw := zip.NewWriter(&buf)

	mw, err := zw.CreateHeader(&zip.FileHeader{Name: "mimetype", Method: zip.Store})
	if err != nil {
		t.Fatal(err)
	}
	_, _ = mw.Write([]byte("application/epub+zip"))

	cw, _ := zw.Create("META-INF/container.xml")
	_, _ = cw.Write([]byte(`<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="EPUB/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>`))

	ow, _ := zw.Create("EPUB/content.opf")
	_, _ = ow.Write([]byte(`<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/opf" version="3.0"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Test Vol 1</dc:title></metadata></package>`))
	if err := zw.Close(); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(epubPath, buf.Bytes(), 0644); err != nil {
		t.Fatal(err)
	}

	if err := patchEPUBSeriesMetadata(epubPath, "Lord of the Mysteries", 4, "https://myanimelist.net/manga/162032"); err != nil {
		t.Fatalf("patchEPUBSeriesMetadata failed: %v", err)
	}

	raw, err := os.ReadFile(epubPath)
	if err != nil {
		t.Fatal(err)
	}
	zr, err := zip.NewReader(bytes.NewReader(raw), int64(len(raw)))
	if err != nil {
		t.Fatal(err)
	}
	if zr.File[0].Name != "mimetype" || zr.File[0].Method != zip.Store {
		t.Fatalf("mimetype must stay first and uncompressed")
	}
	var opf string
	for _, f := range zr.File {
		if f.Name == "EPUB/content.opf" {
			rc, _ := f.Open()
			b := new(bytes.Buffer)
			_, _ = b.ReadFrom(rc)
			rc.Close()
			opf = b.String()
		}
	}
	for _, want := range []string{
		`<dc:subject>novel</dc:subject>`,
		`<dc:identifier id="kodango-mal">https://myanimelist.net/manga/162032</dc:identifier>`,
		`name="calibre:series" content="Lord of the Mysteries"`,
		`name="calibre:series_index" content="4"`,
		`belongs-to-collection`,
	} {
		if !strings.Contains(opf, want) {
			t.Fatalf("patched OPF missing %q:\n%s", want, opf)
		}
	}
}

func TestRepoBooksAndDangoMapping(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	books, err := loadBooks(root, "epub")
	if err != nil {
		t.Fatalf("loadBooks failed: %v", err)
	}
	var lotmGap, coiGap *book
	for i := range books {
		if books[i].ID == "lotm" && books[i].TL == "GapMoe" {
			lotmGap = &books[i]
		}
		if books[i].ID == "coi" && books[i].TL == "GapMoe" {
			coiGap = &books[i]
		}
	}
	if lotmGap == nil || len(lotmGap.Chapters) != 1394 {
		t.Fatalf("expected 1394 LOTM GapMoe chapters, got %v", lotmGap)
	}
	if coiGap == nil || len(coiGap.Chapters) != 1189 {
		t.Fatalf("expected 1189 COI GapMoe chapters, got %v", coiGap)
	}

	cfg, err := loadDangoConfig(root)
	if err != nil {
		t.Fatalf("loadDangoConfig failed: %v", err)
	}
	if len(cfg.Volumes) != 18 {
		t.Fatalf("expected 18 MAL volumes, got %d", len(cfg.Volumes))
	}
	byIdx := map[int]post{}
	for _, p := range lotmGap.Chapters {
		idx, _ := chapterIndex(p)
		byIdx[idx] = p
	}
	totalParts := 0
	for _, dv := range cfg.Volumes {
		md, meta, err := buildDangoVolumeContent(*lotmGap, dv, byIdx, "December 13, 2026")
		if err != nil {
			t.Fatalf("buildDangoVolumeContent vol %d failed: %v", dv.Position, err)
		}
		if !strings.Contains(md, "### Parte ") {
			t.Fatalf("vol %d missing navigable ### Parte subtitle heading", dv.Position)
		}
		if meta["group-position"] != dv.Position {
			t.Fatalf("vol %d group-position mismatch", dv.Position)
		}
		for _, mc := range dv.MALChapters {
			totalParts += len(mc.Parts)
		}
	}
	if totalParts != 1394 {
		t.Fatalf("expected 1394 total parts across 18 volumes, got %d", totalParts)
	}
}
