import { cleanWhitespace, cleanFormData } from "./stringUtils";

describe("stringUtils (trim-only)", () => {
  test("cleanWhitespace only trims leading and trailing spaces", () => {
    expect(cleanWhitespace("   hi    AI   ")).toBe("hi    AI");
    expect(cleanWhitespace("\n  dòng 1   \n  dòng 2  \n")).toBe("dòng 1   \n  dòng 2");
    expect(cleanWhitespace(123)).toBe(123);
    expect(cleanWhitespace(null)).toBeNull();
  });

  test("cleanFormData trims strings recursively and preserves excluded keys", () => {
    const input = {
      name: "  Đại   học   Mở  ",
      password: "  secret  pass  ",
      nested: {
        note: "  giữ   khoảng   trắng  ",
      },
      items: ["  mục   1  ", "  mục   2  "],
    };

    expect(cleanFormData(input)).toEqual({
      name: "Đại   học   Mở",
      password: "  secret  pass  ",
      nested: {
        note: "giữ   khoảng   trắng",
      },
      items: ["mục   1", "mục   2"],
    });
  });
});
