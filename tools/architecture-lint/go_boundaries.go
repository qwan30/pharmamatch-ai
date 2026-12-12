package main

import (
	"fmt"
	"go/ast"
	"go/parser"
	"go/token"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
)

var money = regexp.MustCompile(`/internal/(purchase|invoice|supplier|inventory|platform/money)/`)
var handlers = regexp.MustCompile(`/(handler|handlers|cmd/api)/`)

func main() {
	root := os.Args[1]
	invalid := false
	files := token.NewFileSet()
	err := filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if !strings.HasSuffix(path, ".go") || strings.HasSuffix(path, "_test.go") {
			return nil
		}
		f, err := parser.ParseFile(files, path, nil, 0)
		if err != nil {
			return err
		}
		rel, _ := filepath.Rel(root, path)
		loc := "/" + filepath.ToSlash(rel)
		imports := map[string]string{}
		report := func(n ast.Node, msg string) { fmt.Println(files.Position(n.Pos()), msg); invalid = true }
		infrastructure := strings.HasPrefix(loc, "/internal/platform/db/") || strings.HasPrefix(loc, "/cmd/migrate/") || strings.HasPrefix(loc, "/cmd/seed/")
		for _, i := range f.Imports {
			pkg, _ := strconv.Unquote(i.Path.Value)
			name := filepath.Base(pkg)
			if name == "v5" {
				name = "pgx"
			}
			if i.Name != nil {
				name = i.Name.Name
			}
			imports[name] = pkg
			if !infrastructure && (strings.HasSuffix(pkg, "/pgxpool") || pkg == "database/sql" || pkg == "github.com/jackc/pgx/v5" && name == ".") {
				report(i, "raw-pool")
			}
			if strings.Contains(loc, "/domain/") && (pkg == "net/http" || strings.HasPrefix(pkg, "github.com/go-chi/")) {
				report(i, "domain-http")
			}
			if handlers.MatchString(loc) && strings.HasSuffix(pkg, "/db/queries") {
				report(i, "handler-queries")
			}
		}
		ast.Inspect(f, func(n ast.Node) bool {
			switch v := n.(type) {
			case *ast.Ident:
				if money.MatchString(loc) && (v.Name == "float32" || v.Name == "float64") {
					report(n, "floating-money")
				}
			case *ast.SelectorExpr:
				if x, ok := v.X.(*ast.Ident); ok && !infrastructure && imports[x.Name] == "github.com/jackc/pgx/v5" && (v.Sel.Name == "Tx" || v.Sel.Name == "Conn" || v.Sel.Name == "Connect") {
					report(n, "raw-transaction")
				}
			case *ast.CallExpr:
				if s, ok := v.Fun.(*ast.SelectorExpr); ok && (s.Sel.Name == "Query" || s.Sel.Name == "QueryRow" || s.Sel.Name == "Exec") && len(v.Args) > 1 {
					switch v.Args[1].(type) {
					case *ast.CallExpr, *ast.BinaryExpr:
						report(v, "dynamic-sql")
					}
				}
			}
			return true
		})
		return nil
	})
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	if invalid {
		os.Exit(1)
	}
}
