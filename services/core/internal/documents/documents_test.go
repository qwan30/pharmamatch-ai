package documents

import "testing"

func TestValidateUploadInit(t *testing.T) {
	valid := UploadURLInput{
		Filename:     "quote-2026.xlsx",
		ContentType:  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
		SizeBytes:    18452,
		DeclaredType: "SUPPLIER_QUOTE",
	}
	if err := ValidateUploadURLInput(valid); err != nil {
		t.Fatalf("expected valid input, got %v", err)
	}
	badMime := valid
	badMime.ContentType = "application/zip"
	if err := ValidateUploadURLInput(badMime); err == nil || err.Status != 422 {
		t.Fatalf("expected 422 for unsupported MIME, got %v", err)
	}
	oversize := valid
	oversize.SizeBytes = MaxFileBytes + 1
	if err := ValidateUploadURLInput(oversize); err == nil || err.Status != 413 {
		t.Fatalf("expected 413 for oversize, got %v", err)
	}
	traversal := valid
	traversal.Filename = "../../etc/passwd"
	if err := ValidateUploadURLInput(traversal); err == nil || err.Status != 422 {
		t.Fatalf("expected 422 for path traversal filename, got %v", err)
	}
	xlsm := valid
	xlsm.Filename = "macro.xlsm"
	if err := ValidateUploadURLInput(xlsm); err == nil || err.Status != 422 {
		t.Fatalf("expected 422 for macro xlsm filename, got %v", err)
	}
}
