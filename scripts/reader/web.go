package main

import (
	"bytes"
	"context"
	"fmt"
	"html"
	"image"
	_ "image/jpeg"
	_ "image/png"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"sync/atomic"

	_ "golang.org/x/image/webp"
)

var imageTag = regexp.MustCompile(`(?s)<img\s+[^>]*?>`)
var sourceAttr = regexp.MustCompile(`\bsrc=["']([^"']*)["']`)
var dimensionsAttr = regexp.MustCompile(`\s+(?:width|height)=(?:"[^"]*"|'[^']*'|[^\s>]+)`)
var headings = regexp.MustCompile(`(?m)^#(#+)`)

func webImages(content, root string) string {
	return imageTag.ReplaceAllStringFunc(content, func(tag string) string {
		match := sourceAttr.FindStringSubmatch(tag)
		if len(match) == 0 {
			return tag
		}
		source := strings.ReplaceAll(html.UnescapeString(match[1]), `\`, "/")
		// External images have no local WebP counterpart.
		if strings.HasPrefix(source, "https://") || strings.HasPrefix(source, "http://") || strings.HasPrefix(source, "//") || strings.HasPrefix(source, "data:") {
			return tag
		}
		relative := source
		if i := strings.LastIndex(source, "images/"); i >= 0 {
			relative = source[i+len("images/"):]
		} else {
			relative = filepath.Base(source)
		}
		relative = strings.TrimSuffix(relative, filepath.Ext(relative)) + ".webp"
		if !filepath.IsLocal(filepath.FromSlash(relative)) {
			return tag
		}
		url := "/assets/images/" + relative
		tag = sourceAttr.ReplaceAllStringFunc(tag, func(string) string { return `src="` + html.EscapeString(url) + `"` })
		path := filepath.Join(root, "website/static/assets/images", filepath.FromSlash(relative))
		f, err := os.Open(path)
		if err != nil {
			fmt.Printf("::warning::Image not found: %s\n", path)
			return tag
		}
		defer f.Close()
		config, _, err := image.DecodeConfig(f)
		if err != nil {
			fmt.Printf("::warning::Cannot read image dimensions: %s\n", path)
			return tag
		}
		tag = dimensionsAttr.ReplaceAllString(tag, "")
		attrs := fmt.Sprintf(" width=%d height=%d", config.Width, config.Height)
		if strings.HasSuffix(tag, "/>") {
			return strings.TrimSuffix(tag, "/>") + attrs + " />"
		}
		return strings.TrimSuffix(tag, ">") + attrs + ">"
	})
}

func pandocHTML(ctx context.Context, binary, root, content string) (string, error) {
	cmd := exec.CommandContext(ctx, binary, "-f", "markdown", "-t", "html")
	cmd.Dir = root
	cmd.Stdin = strings.NewReader(content)
	var stdout, stderr bytes.Buffer
	cmd.Stdout, cmd.Stderr = &stdout, &stderr
	if err := cmd.Run(); err != nil {
		return "", fmt.Errorf("pandoc: %w: %s", err, stderr.String())
	}
	if stderr.Len() > 0 {
		fmt.Fprint(os.Stderr, stderr.String())
	}
	return stdout.String(), nil
}

func buildWeb(ctx context.Context, root, binary string, workers int) error {
	if _, err := exec.LookPath(binary); err != nil {
		return err
	}
	template, err := os.ReadFile(filepath.Join(root, "website/src/lib/reader/template.svelte"))
	if err != nil {
		return err
	}
	for _, marker := range []string{"<!-- [DATA] -->", "// [METADATA]"} {
		if !bytes.Contains(template, []byte(marker)) {
			return fmt.Errorf("template missing %s", marker)
		}
	}
	books, err := loadBooks(root, "web")
	if err != nil {
		return err
	}
	output := filepath.Join(root, "website/src/routes/(reader)/read")
	if err := os.MkdirAll(filepath.Dir(output), 0755); err != nil {
		return err
	}
	stage, err := os.MkdirTemp(filepath.Dir(output), ".read-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(stage)
	type task struct {
		post post
		dest string
	}
	var tasks []task
	meta := map[string]map[string][]map[string]any{}
	seen := map[string]bool{}
	for _, b := range books {
		tl := strings.ToLower(b.TL)
		if meta[b.ID] == nil {
			meta[b.ID] = map[string][]map[string]any{}
		}
		meta[b.ID][tl] = []map[string]any{}
		for _, p := range b.Chapters {
			slug := field(p.Meta, "slug")
			if slug == "" {
				continue
			}
			if !safeComponent(slug) {
				return fmt.Errorf("%s: invalid slug %q", p.Path, slug)
			}
			dest := filepath.Join(stage, b.ID, tl, slug, "+page.svelte")
			if seen[dest] {
				return fmt.Errorf("%s: duplicate chapter slug %s", p.Path, slug)
			}
			seen[dest] = true
			meta[b.ID][tl] = append(meta[b.ID][tl], p.Meta)
			tasks = append(tasks, task{p, dest})
		}
	}
	if len(tasks) == 0 {
		return fmt.Errorf("no chapters with slugs to build")
	}
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	jobs := make(chan task)
	var wg sync.WaitGroup
	var firstErr error
	var once sync.Once
	var completed atomic.Int64
	for range workers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for job := range jobs {
				if ctx.Err() != nil {
					continue
				}
				err := func() error {
					content := headings.ReplaceAllString(job.post.Content, "$1")
					htmlText, err := pandocHTML(ctx, binary, root, content)
					if err != nil {
						return fmt.Errorf("%s: %w", job.post.Path, err)
					}
					metadata, err := jsonBytes(job.post.Meta, false)
					if err != nil {
						return err
					}
					// Escape '<' inside the script literal, including a possible </script>.
					literal := strings.ReplaceAll(string(metadata), "<", `\u003c`)
					page := strings.ReplaceAll(string(template), "// [METADATA]", "let ch_meta = "+literal)
					page = strings.ReplaceAll(page, "// [IMG_IMPORT]", "")
					page = strings.ReplaceAll(page, "<!-- [DATA] -->", webImages(htmlText, root))
					if err := os.MkdirAll(filepath.Dir(job.dest), 0755); err != nil {
						return err
					}
					return os.WriteFile(job.dest, []byte(page), 0644)
				}()
				if err != nil {
					once.Do(func() { firstErr = err; cancel() })
					continue
				}
				n := completed.Add(1)
				if n%50 == 0 || n == int64(len(tasks)) {
					fmt.Printf("Progress: [%d/%d]\n", n, len(tasks))
				}
			}
		}()
	}
	for _, job := range tasks {
		select {
		case jobs <- job:
		case <-ctx.Done():
		}
		if ctx.Err() != nil {
			break
		}
	}
	close(jobs)
	wg.Wait()
	if firstErr != nil {
		return firstErr
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	metadata, err := jsonBytes(meta, true)
	if err != nil {
		return err
	}
	// Publish only after every chapter converted successfully.
	if err := os.RemoveAll(output); err != nil {
		return err
	}
	if err := os.Rename(stage, output); err != nil {
		return err
	}
	if err := os.WriteFile(filepath.Join(root, "website/src/lib/meta.json"), metadata, 0644); err != nil {
		return err
	}
	fmt.Println("Website pages generated.")
	return nil
}
