package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"regexp"
	"strings"
	"time"
)

const profanityURL = "https://raw.githubusercontent.com/Bittu5134/ORV-Reader/refs/heads/main/scripts/others/filtered_profanity.txt"

type discussionEvent struct {
	Comment struct {
		Body   string `json:"body"`
		NodeID string `json:"node_id"`
		URL    string `json:"html_url"`
		User   struct {
			Login  string `json:"login"`
			URL    string `json:"html_url"`
			Avatar string `json:"avatar_url"`
		} `json:"user"`
	} `json:"comment"`
	Discussion struct {
		Title string `json:"title"`
	} `json:"discussion"`
}

var pseudoTags = regexp.MustCompile(`(?s)<!--.*?-->|<([^>]+)>`)
var htmlComments = regexp.MustCompile(`(?s)<!--.*?-->`)
var quoteStart = regexp.MustCompile(`(?m)^>([^\s])`)
var markdownHeading = regexp.MustCompile(`(?m)^#+\s+([^\n]*)`)
var embeddedImage = regexp.MustCompile(`!\[.*?\]\((https?://.*?)\)|<img\s+[^>]*src="([^"]+)"`)
var allowedTags = strings.Fields("br b i strong em code pre a img p div span details summary spoiler ul ol li")

func sanitizeGitHub(body string) string {
	var out strings.Builder
	previous := 0
	for _, loc := range pseudoTags.FindAllStringIndex(body, -1) {
		out.WriteString(body[previous:loc[0]])
		tag := body[loc[0]:loc[1]]
		fields := strings.Fields(strings.Trim(tag, "<>"))
		allowed := strings.HasPrefix(tag, "<!--") || (loc[0] > 0 && body[loc[0]-1] == '\\')
		if len(fields) > 0 {
			name := strings.ToLower(strings.Trim(fields[0], "/"))
			for _, actual := range allowedTags {
				if name == actual {
					allowed = true
					break
				}
			}
		}
		if allowed {
			out.WriteString(tag)
		} else {
			out.WriteString(`\<` + tag[1:len(tag)-1] + `\>`)
		}
		previous = loc[1]
	}
	out.WriteString(body[previous:])
	return out.String()
}

func discordText(body string) string {
	body = htmlComments.ReplaceAllString(body, "")
	body = quoteStart.ReplaceAllString(body, "> $1")
	return markdownHeading.ReplaceAllString(body, "**$1**")
}

// Match complete words/phrases and common character substitutions used by the
// previous filter, without matching a trigger inside an unrelated longer word.
func containsTrigger(body string, words []string) bool {
	variants := map[rune]string{'a': "[a@*4]", 'i': "[i*l1]", 'o': "[o*0@]", 'u': "[u*v]", 'v': "[v*u]", 'l': "[l1]", 'e': "[e*3]", 's': "[s$5]", 't': "[t7]"}
	for _, word := range words {
		word = strings.ToLower(strings.TrimSpace(word))
		if word == "" || word == "word1" || word == "word2" {
			continue
		}
		var pattern strings.Builder
		pattern.WriteString(`(?i)(^|[^\pL\pN_])`)
		for _, r := range word {
			if replacement, ok := variants[r]; ok {
				pattern.WriteString(replacement)
			} else if r == ' ' {
				pattern.WriteString(`[^\pL\pN_]+`)
			} else {
				pattern.WriteString(regexp.QuoteMeta(string(r)))
			}
		}
		pattern.WriteString(`($|[^\pL\pN_])`)
		if regexp.MustCompile(pattern.String()).MatchString(body) {
			return true
		}
	}
	return false
}

func fetchWords(ctx context.Context, client *http.Client, address string) []string {
	words := []string{"spoiler", "spoil", "bittu", "realnpc"}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, address, nil)
	if err != nil {
		return words
	}
	resp, err := client.Do(req)
	if err != nil {
		fmt.Println("::warning::Word list unavailable; using built-in triggers")
		return words
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		fmt.Println("::warning::Word list unavailable; using built-in triggers")
		return words
	}
	body, err := io.ReadAll(io.LimitReader(resp.Body, 2<<20))
	if err == nil {
		words = append(words, strings.Split(string(body), "\n")...)
	}
	return words
}

func postJSON(ctx context.Context, client *http.Client, address, token string, payload any) ([]byte, error) {
	body, err := json.Marshal(payload)
	if err != nil {
		return nil, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, address, bytes.NewReader(body))
	if err != nil {
		return nil, fmt.Errorf("invalid request URL")
	}
	req.Header.Set("Content-Type", "application/json")
	if token != "" {
		req.Header.Set("Authorization", "Bearer "+token)
	}
	resp, err := client.Do(req)
	// Do not log the URL: Discord webhook URLs contain a secret.
	if err != nil {
		return nil, fmt.Errorf("HTTP request failed (connection, timeout or cancellation)")
	}
	defer resp.Body.Close()
	data, err := io.ReadAll(io.LimitReader(resp.Body, 2<<20))
	if err != nil {
		return nil, err
	}
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return nil, fmt.Errorf("HTTP request returned status %d", resp.StatusCode)
	}
	return data, nil
}

func bridgeDiscussion(ctx context.Context, client *http.Client, event discussionEvent, token, graphql, webhook string, words []string) error {
	comment := event.Comment
	if comment.NodeID == "" || comment.URL == "" || comment.User.Login == "" || event.Discussion.Title == "" {
		return fmt.Errorf("event is missing required comment/discussion fields")
	}
	if sanitized := sanitizeGitHub(comment.Body); sanitized != comment.Body {
		payload := map[string]any{
			"query":     `mutation($id: ID!, $body: String!) { updateDiscussionComment(input: {commentId: $id, body: $body}) { comment { body } } }`,
			"variables": map[string]string{"id": comment.NodeID, "body": sanitized},
		}
		data, err := postJSON(ctx, client, graphql, token, payload)
		if err != nil {
			return fmt.Errorf("patch GitHub comment: %w", err)
		}
		var result struct {
			Errors []json.RawMessage `json:"errors"`
			Data   struct {
				Update json.RawMessage `json:"updateDiscussionComment"`
			} `json:"data"`
		}
		if err := json.Unmarshal(data, &result); err != nil {
			return fmt.Errorf("invalid GraphQL response: %w", err)
		}
		if len(result.Errors) > 0 || len(result.Data.Update) == 0 || string(result.Data.Update) == "null" {
			return fmt.Errorf("GitHub rejected the comment update")
		}
		fmt.Println("Patched GitHub comment.")
	}
	body := discordText(comment.Body)
	embed := map[string]any{
		"title": event.Discussion.Title, "url": comment.URL, "color": 0xFF865B, "description": body,
		"author": map[string]string{"name": comment.User.Login, "url": comment.User.URL, "icon_url": comment.User.Avatar},
	}
	if match := embeddedImage.FindStringSubmatch(body); len(match) > 0 {
		url := match[1]
		if url == "" {
			url = match[2]
		}
		embed["image"] = map[string]string{"url": url}
	}
	payload := map[string]any{"embeds": []any{embed}}
	if containsTrigger(body, words) {
		payload["content"] = "||<@818428347151024199>||"
	}
	if _, err := postJSON(ctx, client, webhook, "", payload); err != nil {
		return fmt.Errorf("send Discord notification: %w", err)
	}
	fmt.Println("Posted to Discord.")
	return nil
}

func discussionFromEnv(ctx context.Context) error {
	for _, name := range []string{"DISCORD_MAIN", "GITHUB_TOKEN", "GITHUB_EVENT_PATH"} {
		if os.Getenv(name) == "" {
			return fmt.Errorf("missing environment variable %s", name)
		}
	}
	data, err := os.ReadFile(os.Getenv("GITHUB_EVENT_PATH"))
	if err != nil {
		return err
	}
	var event discussionEvent
	if err := json.Unmarshal(data, &event); err != nil {
		return err
	}
	client := &http.Client{Timeout: 15 * time.Second}
	words := fetchWords(ctx, client, profanityURL)
	return bridgeDiscussion(ctx, client, event, os.Getenv("GITHUB_TOKEN"), "https://api.github.com/graphql", os.Getenv("DISCORD_MAIN"), words)
}
