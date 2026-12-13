// Reader builds the website/EPUBs and bridges discussion comments.
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"runtime"
)

func main() {
	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt)
	defer cancel()
	if err := run(ctx, os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(ctx context.Context, args []string) error {
	if len(args) == 0 {
		return errors.New("usage: reader <web|epub|discussion> [--root .] [--workers N] [--pandoc pandoc]")
	}
	flags := flag.NewFlagSet(args[0], flag.ContinueOnError)
	root := flags.String("root", ".", "repository root")
	workers := flags.Int("workers", min(runtime.NumCPU(), 8), "maximum concurrent Pandoc processes")
	pandoc := flags.String("pandoc", "pandoc", "Pandoc executable")
	if err := flags.Parse(args[1:]); err != nil {
		return err
	}
	if flags.NArg() != 0 || *workers < 1 {
		return errors.New("unexpected arguments or invalid worker count")
	}
	absRoot, err := filepath.Abs(*root)
	if err != nil {
		return err
	}
	switch args[0] {
	case "web":
		return buildWeb(ctx, absRoot, *pandoc, *workers)
	case "epub":
		return buildEPUB(ctx, absRoot, *pandoc, *workers)
	case "discussion":
		return discussionFromEnv(ctx)
	default:
		return fmt.Errorf("unknown command %q", args[0])
	}
}
