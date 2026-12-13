package command

import (
	"bytes"
	"encoding/json"
	"net/url"
)

type Request struct {
	Operation, Actor, ID, MappingID, After string
	Revision, Version                      int64
	Limit                                  int32
	Filters                                url.Values
	Body                                   json.RawMessage
}
type Result struct {
	ID      string
	Version int64
	Data    json.RawMessage
	Rows    []json.RawMessage
}

func Item(id string, version int64, data any) (Result, error) {
	raw, err := json.Marshal(data)
	return Result{ID: id, Version: version, Data: raw}, err
}

func List(rows [][]byte) (Result, error) {
	items := make([]json.RawMessage, len(rows))
	for i, row := range rows {
		items[i] = row
	}
	return Result{Rows: items}, nil
}

type Failure struct {
	Code    string
	Status  int
	Current int64
}

func (f *Failure) Error() string               { return f.Code }
func Problem(code string, status int) *Failure { return &Failure{Code: code, Status: status} }
func Stale(v int64) *Failure                   { return &Failure{"STALE_VERSION", 409, v} }

func Decode(body json.RawMessage, value any) error {
	dec := json.NewDecoder(bytes.NewReader(body))
	dec.DisallowUnknownFields()
	if !json.Valid(body) || dec.Decode(value) != nil {
		return Problem("INVALID", 422)
	}
	return nil
}
