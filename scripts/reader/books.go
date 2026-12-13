package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"

	"go.yaml.in/yaml/v3"
)

type post struct {
	Meta    map[string]any
	Content string
	Header  string
	Path    string
}

type book struct {
	Master   post
	ID, TL   string
	Chapters []post
}

func readPost(path string) (post, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return post{}, err
	}
	text := strings.ReplaceAll(strings.TrimPrefix(string(data), "\ufeff"), "\r\n", "\n")
	lines := strings.Split(text, "\n")
	if len(lines) < 3 || strings.TrimSpace(lines[0]) != "---" {
		return post{}, fmt.Errorf("%s: missing YAML frontmatter", path)
	}
	for i := 1; i < len(lines); i++ {
		if strings.TrimSpace(lines[i]) != "---" {
			continue
		}
		header := strings.Join(lines[1:i], "\n")
		var meta map[string]any
		if err := yaml.Unmarshal([]byte(header), &meta); err != nil {
			return post{}, fmt.Errorf("%s: %w", path, err)
		}
		return post{Meta: meta, Content: strings.TrimSpace(strings.Join(lines[i+1:], "\n")), Header: header, Path: path}, nil
	}
	return post{}, fmt.Errorf("%s: unterminated YAML frontmatter", path)
}

func field(meta map[string]any, key string) string {
	if meta[key] == nil {
		return ""
	}
	return fmt.Sprint(meta[key])
}

func safeComponent(value string) bool {
	return value != "" && value != "." && value != ".." && !strings.ContainsAny(value, "/\\:\x00")
}

func chapterIndex(p post) (int, error) {
	n, err := strconv.Atoi(field(p.Meta, "index"))
	if err != nil {
		return 0, fmt.Errorf("%s: invalid chapter index", p.Path)
	}
	return n, nil
}

func loadBooks(root, kind string) ([]book, error) {
	data, err := os.ReadFile(filepath.Join(root, "scripts/books.json"))
	if err != nil {
		return nil, err
	}
	var config map[string][]string
	if err := json.Unmarshal(data, &config); err != nil {
		return nil, err
	}
	var books []book
	seen := map[string]bool{}
	for _, source := range config[kind] {
		if !filepath.IsLocal(source) {
			return nil, fmt.Errorf("invalid source path %q", source)
		}
		dir := filepath.Join(root, source)
		master, err := readPost(filepath.Join(dir, "0000.md"))
		if os.IsNotExist(err) && kind == "web" {
			fmt.Printf("Skipping %s (source or 0000.md missing)\n", source)
			continue
		}
		if err != nil {
			return nil, err
		}
		b := book{Master: master, ID: field(master.Meta, "metaBook"), TL: field(master.Meta, "metaTl")}
		if !safeComponent(b.ID) || !safeComponent(b.TL) {
			return nil, fmt.Errorf("%s: invalid book ID or translation", source)
		}
		key := b.ID + "/" + strings.ToLower(b.TL)
		if seen[key] {
			return nil, fmt.Errorf("duplicate book %s", key)
		}
		seen[key] = true
		files, err := os.ReadDir(dir)
		if err != nil {
			return nil, err
		}
		for _, f := range files {
			if f.IsDir() || f.Name() == "0000.md" || !strings.HasSuffix(f.Name(), ".md") {
				continue
			}
			p, err := readPost(filepath.Join(dir, f.Name()))
			if err != nil {
				return nil, err
			}
			if _, err := chapterIndex(p); err != nil {
				return nil, err
			}
			b.Chapters = append(b.Chapters, p)
		}
		sort.SliceStable(b.Chapters, func(i, j int) bool {
			a, _ := chapterIndex(b.Chapters[i])
			c, _ := chapterIndex(b.Chapters[j])
			return a < c
		})
		fmt.Printf("Indexed %d chapters for %s\n", len(b.Chapters), key)
		books = append(books, b)
	}
	if len(books) == 0 {
		return nil, fmt.Errorf("no %s books configured or available", kind)
	}
	return books, nil
}

func jsonBytes(value any, indent bool) ([]byte, error) {
	var out bytes.Buffer
	encoder := json.NewEncoder(&out)
	encoder.SetEscapeHTML(false)
	if indent {
		encoder.SetIndent("", "  ")
	}
	if err := encoder.Encode(value); err != nil {
		return nil, err
	}
	return bytes.TrimSuffix(out.Bytes(), []byte("\n")), nil
}
